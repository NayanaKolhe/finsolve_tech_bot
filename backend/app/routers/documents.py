"""
Documents router.

Endpoints:
  GET    /documents                   – list documents (RBAC filtered)
  GET    /documents/scan              – scan DATA_DIR and show files + status
  POST   /documents/ingest            – ingest files from DATA_DIR (admin only)
  GET    /documents/{id}/status       – check ingestion status
  DELETE /documents/{id}              – remove document record + Qdrant vectors (admin)
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import shutil

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status

from app.config import settings
from app.core.rbac import get_allowed_collections
from app.database import get_db, get_raw_connection
from app.models.user import User
from app.schemas.document import DocumentListResponse, DocumentResponse, DocumentStatusResponse
from app.services.auth_service import get_current_active_user, require_admin
from app.services.ingestion_service import delete_document_vectors, ingest_document

router = APIRouter(prefix="/documents", tags=["Documents"])

VALID_COLLECTIONS = {"general", "finance", "engineering", "marketing", "hr"}

# Maps subfolder name → collection name
COLLECTION_FOLDER_MAP = {
    "general":     "general",
    "finance":     "finance",
    "engineering": "engineering",
    "marketing":   "marketing",
    "hr":          "hr",
}

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".txt", ".docx", ".pptx", ".xlsx", ".csv"}


def _row_to_doc_response(row: dict) -> DocumentResponse:
    return DocumentResponse(
        id=row["id"],
        filename=row["filename"],
        original_filename=row["original_filename"],
        collection=row["collection"],
        file_size=row["file_size"],
        status=row["status"],
        qdrant_collection=row.get("qdrant_collection"),
        chunk_count=row.get("chunk_count"),
        ingested_at=row.get("ingested_at"),
        uploaded_by=row.get("uploaded_by"),
        created_at=row["created_at"],
    )


# ---------------------------------------------------------------------------
# GET /documents
# ---------------------------------------------------------------------------

@router.get("", response_model=DocumentListResponse, summary="List documents")
async def list_documents(
    collection: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    conn=Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DocumentListResponse:
    """List documents accessible to the current user's role."""
    accessible = get_allowed_collections(current_user.role)

    if collection is not None:
        if collection not in VALID_COLLECTIONS:
            raise HTTPException(status_code=422, detail=f"Invalid collection '{collection}'")
        if current_user.role != "c_level" and collection not in accessible:
            raise HTTPException(status_code=403, detail=f"No access to '{collection}' collection")

    cursor = conn.cursor(dictionary=True)

    if current_user.role == "c_level":
        if collection:
            cursor.execute("SELECT COUNT(*) AS cnt FROM documents WHERE collection = %s", (collection,))
            total = cursor.fetchone()["cnt"]
            cursor.execute(
                "SELECT * FROM documents WHERE collection = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
                (collection, limit, skip),
            )
        else:
            cursor.execute("SELECT COUNT(*) AS cnt FROM documents")
            total = cursor.fetchone()["cnt"]
            cursor.execute("SELECT * FROM documents ORDER BY created_at DESC LIMIT %s OFFSET %s", (limit, skip))
    else:
        placeholders = ", ".join(["%s"] * len(accessible))
        if collection:
            cursor.execute(
                f"SELECT COUNT(*) AS cnt FROM documents WHERE collection = %s AND collection IN ({placeholders})",
                (collection, *accessible),
            )
            total = cursor.fetchone()["cnt"]
            cursor.execute(
                f"SELECT * FROM documents WHERE collection = %s AND collection IN ({placeholders}) ORDER BY created_at DESC LIMIT %s OFFSET %s",
                (collection, *accessible, limit, skip),
            )
        else:
            cursor.execute(
                f"SELECT COUNT(*) AS cnt FROM documents WHERE collection IN ({placeholders})",
                tuple(accessible),
            )
            total = cursor.fetchone()["cnt"]
            cursor.execute(
                f"SELECT * FROM documents WHERE collection IN ({placeholders}) ORDER BY created_at DESC LIMIT %s OFFSET %s",
                (*accessible, limit, skip),
            )

    rows = cursor.fetchall()
    cursor.close()
    return DocumentListResponse(total=total, documents=[_row_to_doc_response(r) for r in rows])


# ---------------------------------------------------------------------------
# GET /documents/scan
# ---------------------------------------------------------------------------

@router.get("/scan", summary="Scan DATA_DIR and show files with ingestion status (admin only)")
async def scan_data_directory(
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    """
    Scans the fixed data directory and returns all discovered files
    along with whether they have already been ingested.
    """
    data_dir = Path(settings.DATA_DIR)
    if not data_dir.exists():
        raise HTTPException(status_code=404, detail=f"DATA_DIR not found: {data_dir}")

    # Fetch all ingested filenames from DB
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT original_filename, collection, status FROM documents")
    ingested = {(r["original_filename"], r["collection"]): r["status"] for r in cursor.fetchall()}
    cursor.close()

    result = {}
    for folder, collection in COLLECTION_FOLDER_MAP.items():
        folder_path = data_dir / folder
        if not folder_path.exists():
            result[collection] = []
            continue

        files = []
        for f in sorted(folder_path.iterdir()):
            if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS:
                db_status = ingested.get((f.name, collection), "not_ingested")
                files.append({"filename": f.name, "size_kb": round(f.stat().st_size / 1024, 1), "status": db_status})
        result[collection] = files

    return {"data_dir": str(data_dir), "collections": result}


# ---------------------------------------------------------------------------
# POST /documents/upload
# ---------------------------------------------------------------------------

@router.post("/upload", status_code=status.HTTP_201_CREATED, summary="Upload a file to a collection folder (admin only)")
async def upload_document(
    background_tasks: BackgroundTasks,
    # 'collection' tells us which sub-folder to save the file into
    collection: str = Form(..., description="Target collection: general | finance | engineering | marketing | hr"),
    # 'file' is the uploaded file sent as multipart/form-data
    file: UploadFile = File(..., description="The document file to upload (PDF, DOCX, TXT, CSV, etc.)"),
    conn=Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Upload a single document to a chosen collection folder inside DATA_DIR.

    - The file is saved to  DATA_DIR/<collection>/<filename>
    - A DB record is inserted with status='pending'
    - Ingestion into Qdrant is triggered automatically in the background
    - Supported types: .pdf  .docx  .txt  .md  .csv  .pptx  .xlsx
    """

    # ── Validate collection name ─────────────────────────────────────────────
    if collection not in COLLECTION_FOLDER_MAP:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid collection '{collection}'. Choose from: {list(COLLECTION_FOLDER_MAP)}",
        )

    # ── Validate file extension ──────────────────────────────────────────────
    filename = file.filename or "unnamed"
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    # ── Save file to DATA_DIR/<collection>/ ─────────────────────────────────
    data_dir = Path(settings.DATA_DIR)
    dest_folder = data_dir / collection
    dest_folder.mkdir(parents=True, exist_ok=True)   # create folder if it doesn't exist

    dest_path = dest_folder / filename

    # If a file with the same name already exists, add a numeric suffix
    # e.g. report.pdf → report_1.pdf  so we never silently overwrite
    if dest_path.exists():
        stem = Path(filename).stem
        counter = 1
        while dest_path.exists():
            dest_path = dest_folder / f"{stem}_{counter}{suffix}"
            counter += 1

    # Write the uploaded bytes to disk
    with dest_path.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    saved_filename = dest_path.name   # might differ if we had to rename

    # ── Insert DB record ─────────────────────────────────────────────────────
    file_size = dest_path.stat().st_size
    ins_cursor = conn.cursor(dictionary=True)
    ins_cursor.execute(
        """
        INSERT INTO documents
            (filename, original_filename, collection, file_path, file_size, status, qdrant_collection, uploaded_by)
        VALUES (%s, %s, %s, %s, %s, 'pending', 'finbot_docs', %s)
        """,
        (saved_filename, filename, collection, str(dest_path), file_size, current_user.id),
    )
    conn.commit()
    doc_id = ins_cursor.lastrowid
    ins_cursor.close()

    # ── Kick off background ingestion ────────────────────────────────────────
    bg_conn = get_raw_connection()
    background_tasks.add_task(ingest_document, doc_id, bg_conn)

    return {
        "message": f"'{saved_filename}' uploaded to '{collection}' and queued for ingestion.",
        "document_id": doc_id,
        "collection": collection,
        "saved_as": saved_filename,
        "size_bytes": file_size,
    }


# ---------------------------------------------------------------------------
# POST /documents/ingest
# ---------------------------------------------------------------------------

@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED, summary="Ingest files from DATA_DIR (admin only)")
async def ingest_from_data_dir(
    background_tasks: BackgroundTasks,
    collection: Optional[str] = None,
    conn=Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Scan the fixed DATA_DIR and ingest any files not yet in the database.

    - Pass `?collection=finance` to ingest only one collection folder.
    - Omit `collection` to ingest all four folders.
    - Already-ingested files (by filename + collection) are skipped.
    """
    data_dir = Path(settings.DATA_DIR)
    if not data_dir.exists():
        raise HTTPException(status_code=404, detail=f"DATA_DIR not found: {data_dir}")

    folders = (
        {collection: COLLECTION_FOLDER_MAP[collection]}
        if collection and collection in COLLECTION_FOLDER_MAP
        else COLLECTION_FOLDER_MAP
    )
    if collection and collection not in COLLECTION_FOLDER_MAP:
        raise HTTPException(status_code=422, detail=f"Invalid collection '{collection}'. Valid: {list(COLLECTION_FOLDER_MAP)}")

    # Find already-ingested filenames per collection
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT original_filename, collection FROM documents")
    already_ingested = {(r["original_filename"], r["collection"]) for r in cursor.fetchall()}
    cursor.close()

    queued, skipped = [], []

    for folder, col in folders.items():
        folder_path = data_dir / folder
        if not folder_path.exists():
            continue

        for f in sorted(folder_path.iterdir()):
            if not f.is_file() or f.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if (f.name, col) in already_ingested:
                skipped.append(f.name)
                continue

            # Register document in DB
            file_size = f.stat().st_size
            ins_cursor = conn.cursor(dictionary=True)
            ins_cursor.execute(
                """
                INSERT INTO documents
                    (filename, original_filename, collection, file_path, file_size, status, qdrant_collection, uploaded_by)
                VALUES (%s, %s, %s, %s, %s, 'pending', 'finbot_docs', %s)
                """,
                (f.name, f.name, col, str(f), file_size, current_user.id),
            )
            conn.commit()
            doc_id = ins_cursor.lastrowid
            ins_cursor.close()

            # Schedule background ingestion with its own connection
            bg_conn = get_raw_connection()
            background_tasks.add_task(ingest_document, doc_id, bg_conn)
            queued.append({"id": doc_id, "filename": f.name, "collection": col})

    return {
        "message": f"Queued {len(queued)} file(s) for ingestion, skipped {len(skipped)} already-ingested.",
        "queued": queued,
        "skipped": skipped,
    }


# ---------------------------------------------------------------------------
# GET /documents/{document_id}/status
# ---------------------------------------------------------------------------

@router.get("/{document_id}/status", response_model=DocumentStatusResponse, summary="Check ingestion status")
async def get_document_status(
    document_id: int,
    conn=Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DocumentStatusResponse:
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, original_filename, collection, status, chunk_count, ingested_at FROM documents WHERE id = %s",
        (document_id,),
    )
    row = cursor.fetchone()
    cursor.close()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    accessible = get_allowed_collections(current_user.role)
    if current_user.role != "c_level" and row["collection"] not in accessible:
        raise HTTPException(status_code=403, detail="You do not have access to this document")

    messages = {
        "pending":    "Document is queued for ingestion",
        "processing": "Document is currently being processed",
        "completed":  f"Ingested successfully ({row['chunk_count']} chunks)",
        "failed":     "Ingestion failed. Try re-ingesting via POST /documents/ingest",
    }
    return DocumentStatusResponse(
        id=row["id"],
        filename=row["original_filename"],
        status=row["status"],
        chunk_count=row.get("chunk_count"),
        ingested_at=row.get("ingested_at"),
        message=messages.get(row["status"], ""),
    )


# ---------------------------------------------------------------------------
# DELETE /documents/{document_id}
# ---------------------------------------------------------------------------

@router.delete("/{document_id}", status_code=status.HTTP_200_OK, summary="Remove document record (admin only)")
async def delete_document(
    document_id: int,
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    """
    Removes the document record from the DB and deletes its vectors from Qdrant.
    The source file in DATA_DIR is NOT deleted.
    """
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, original_filename FROM documents WHERE id = %s", (document_id,))
    row = cursor.fetchone()
    cursor.close()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    try:
        delete_document_vectors(document_id)
    except Exception:
        pass

    del_cursor = conn.cursor()
    del_cursor.execute("DELETE FROM documents WHERE id = %s", (document_id,))
    conn.commit()
    del_cursor.close()

    return {"message": f"Document '{row['original_filename']}' removed. Source file in DATA_DIR is unchanged."}
