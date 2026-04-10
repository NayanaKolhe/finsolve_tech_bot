# ingestion_service.py
#
# This file handles reading documents and storing them in the vector database (Qdrant).
# This process is called "ingestion" or "indexing".
#
# What this file does step by step:
#   1. Read a document file (PDF, DOCX, MD, or CSV)
#   2. Split the document into smaller pieces called "chunks"
#   3. Turn each chunk into a list of numbers called an "embedding" (vector)
#      — similar text will have similar numbers, which enables semantic search
#   4. Store each chunk + its embedding in Qdrant (the vector database)
#   5. Update the MySQL database to say the document was ingested successfully

import logging
import uuid
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

# The name of our Qdrant collection (like a table in a normal database)
QDRANT_COLLECTION = "finbot_docs"

# The embedding model name — this converts text into numbers
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# How many numbers are in each embedding vector (must match the model)
EMBEDDING_DIM = 384


# ─────────────────────────────────────────────
# QDRANT CLIENT
# Qdrant is our vector database. We connect to it once and reuse the connection.
# ─────────────────────────────────────────────

# This holds our Qdrant connection after it's created the first time
_qdrant_client = None


def _get_qdrant_client():
    """
    Get the Qdrant client (database connection).
    Creates it on the first call and reuses it after that.

    Two modes:
    - If QDRANT_HOST is set in .env → connect to a remote Qdrant server
    - If QDRANT_HOST is empty       → use local file storage (no server needed)
    """
    global _qdrant_client

    # If already connected, return the existing connection
    if _qdrant_client is not None:
        return _qdrant_client

    from qdrant_client import QdrantClient

    if settings.QDRANT_HOST:
        # Connect to a remote Qdrant server (e.g. Docker container)
        _qdrant_client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
        )
        logger.info("Connected to remote Qdrant at %s:%s", settings.QDRANT_HOST, settings.QDRANT_PORT)
    else:
        # Use local file storage — Qdrant saves everything to a folder on disk
        import os
        os.makedirs(settings.QDRANT_LOCAL_PATH, exist_ok=True)
        _qdrant_client = QdrantClient(path=settings.QDRANT_LOCAL_PATH)
        logger.info("Using local Qdrant storage at: %s", settings.QDRANT_LOCAL_PATH)

    # Make sure our collection exists (create it if it doesn't)
    _create_collection_if_needed(_qdrant_client)

    return _qdrant_client


def _create_collection_if_needed(client):
    """
    Check if our Qdrant collection exists. If not, create it.
    A collection in Qdrant is like a table in a relational database.
    """
    from qdrant_client import models

    # Get the list of all existing collections
    existing_collections = [c.name for c in client.get_collections().collections]

    if QDRANT_COLLECTION not in existing_collections:
        # Create the collection with settings for our embedding model
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=models.VectorParams(
                size=EMBEDDING_DIM,          # each vector has 384 numbers
                distance=models.Distance.COSINE,  # how we measure similarity
            ),
        )
        logger.info("Created Qdrant collection: %s", QDRANT_COLLECTION)


# ─────────────────────────────────────────────
# EMBEDDING MODEL
# We use sentence-transformers to convert text into vectors (lists of numbers).
# This runs locally — no internet or API key needed.
# ─────────────────────────────────────────────

# This holds our embedding model after it's loaded the first time
_embedding_model = None


def _get_embedding_model():
    """
    Load the sentence-transformers model.
    Only loads it once — loading takes a few seconds.
    """
    global _embedding_model

    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
        logger.info("Embedding model loaded: %s", EMBEDDING_MODEL)

    return _embedding_model


def embed_texts(list_of_texts):
    """
    Convert a list of text strings into vectors (lists of numbers).

    Example:
      Input:  ["What is the leave policy?"]
      Output: [[0.12, -0.34, 0.56, ...]]  (384 numbers)

    We process in batches of 64 to avoid memory issues with large documents.
    """
    model = _get_embedding_model()
    all_vectors = []
    batch_size = 64

    for start_index in range(0, len(list_of_texts), batch_size):
        # Take the next batch of texts
        batch = list_of_texts[start_index : start_index + batch_size]

        # Clean up the texts (remove newlines, extra spaces)
        cleaned_batch = [text.replace("\n", " ").strip() for text in batch]

        try:
            # Convert texts to vectors
            vectors = model.encode(cleaned_batch, convert_to_numpy=True)
            all_vectors.extend(vectors.tolist())

        except Exception as error:
            logger.error("Embedding failed for batch starting at %d: %s", start_index, error)
            # If embedding fails, add zero vectors as a placeholder
            zero_vector = [0.0] * EMBEDDING_DIM
            for _ in cleaned_batch:
                all_vectors.append(zero_vector)

    return all_vectors


# ─────────────────────────────────────────────
# CSV CHUNKING
# For CSV files (like hr_data.csv), we treat each row as one chunk.
# We format the row as "column_name: value, column_name: value, ..."
# ─────────────────────────────────────────────

def _chunk_csv_file(file_path, source_filename, collection, document_id):
    """
    Read a CSV file and turn each row into a chunk.

    Example row in hr_data.csv:
      employee_id: FINEMP1011, full_name: Ravi Kumar, salary: 885765, ...

    file_path       — full path to the CSV file
    source_filename — just the filename (e.g. "hr_data.csv")
    collection      — which collection this belongs to (e.g. "hr")
    document_id     — the MySQL ID of this document
    """
    import csv
    from app.core.rbac import ROLE_ACCESS

    # Find out which roles can see this collection
    access_roles = []
    for role, collections in ROLE_ACCESS.items():
        if collection in collections:
            access_roles.append(role)

    chunks = []

    with open(file_path, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)

        for row in reader:
            # Skip rows where all values are empty
            non_empty_values = [v.strip() for v in row.values() if v and v.strip()]
            if not non_empty_values:
                continue

            # Format the row as "key: value, key: value, ..."
            row_text = ", ".join(
                f"{column}: {value}"
                for column, value in row.items()
                if value and value.strip()
            )

            chunk = {
                "text":            row_text,
                "source_document": source_filename,
                "collection":      collection,
                "access_roles":    access_roles,
                "section_title":   "",
                "page_number":     None,
                "chunk_type":      "text",
                "parent_chunk_id": None,
                "document_id":     document_id,
            }
            chunks.append(chunk)

    logger.info("CSV '%s' → %d chunks (collection=%s)", source_filename, len(chunks), collection)
    return chunks


# ─────────────────────────────────────────────
# DOCUMENT CHUNKING
# For PDF, DOCX, and MD files, we use Docling to parse the document
# and then split it into chunks by section.
# ─────────────────────────────────────────────

def _parse_document_with_docling(file_path):
    """
    Use Docling to read and parse a document file.
    Docling can handle PDF, DOCX, PPTX, and Markdown files.
    Returns a Docling document object that we can iterate over.
    """
    from docling.document_converter import DocumentConverter

    converter = DocumentConverter()
    result = converter.convert(file_path)
    return result.document


def _chunk_document(parsed_doc, source_filename, collection, document_id):
    """
    Split a Docling document into smaller chunks.

    How chunking works:
    - We go through the document item by item (headings, paragraphs, tables)
    - We collect text into a "buffer" (temporary list)
    - When we hit a new heading, we save the buffer as a chunk and start fresh
    - When the buffer gets too big (800+ characters), we also save it as a chunk

    This way each chunk is about one topic/section, which helps the AI
    find the most relevant piece of text for a given question.

    parsed_doc      — Docling document object
    source_filename — e.g. "employee_handbook.pdf"
    collection      — e.g. "general"
    document_id     — MySQL ID of this document
    """
    from app.core.rbac import ROLE_ACCESS

    # Find which roles can access this collection
    access_roles = []
    for role, collections in ROLE_ACCESS.items():
        if collection in collections:
            access_roles.append(role)

    # Max number of characters before we save the buffer as a chunk
    MAX_CHUNK_SIZE = 800

    # These label types indicate a new section heading
    HEADING_LABELS = {"section_header", "title", "chapter_title", "heading"}

    # The list of chunks we will return
    chunks = []

    # Current state while we loop through document items
    current_heading = ""     # the last heading we saw
    current_page    = None   # the page number of the current buffer
    current_type    = "text" # "text", "table", or "code"
    buffer          = []     # text pieces collected so far in this chunk

    def save_buffer_as_chunk():
        """
        Join all items in the buffer into one chunk and add it to our list.
        Clears the buffer after saving.
        """
        combined_text = " ".join(buffer).strip()
        if combined_text:
            chunks.append({
                "text":            combined_text,
                "source_document": source_filename,
                "collection":      collection,
                "access_roles":    access_roles,
                "section_title":   current_heading,
                "page_number":     current_page,
                "chunk_type":      current_type,
                "parent_chunk_id": None,
                "document_id":     document_id,
            })

    # Try to iterate over document items using Docling's API
    try:
        document_items = list(parsed_doc.iterate_items())
    except Exception:
        # If Docling's iterate_items() fails, fall back to plain text splitting
        logger.warning("iterate_items() failed for %s, using markdown fallback", source_filename)

        try:
            full_text = parsed_doc.export_to_markdown()
        except Exception:
            full_text = str(parsed_doc)

        # Split by blank lines to get paragraphs
        paragraphs = [p.strip() for p in full_text.split("\n\n") if p.strip()]

        for paragraph in paragraphs:
            chunks.append({
                "text":            paragraph[:1500],  # cap at 1500 chars
                "source_document": source_filename,
                "collection":      collection,
                "access_roles":    access_roles,
                "section_title":   "",
                "page_number":     None,
                "chunk_type":      "text",
                "parent_chunk_id": None,
                "document_id":     document_id,
            })

        return chunks

    # Process each item in the document
    for item, _level in document_items:
        item_text  = getattr(item, "text", "") or ""
        item_label = str(getattr(item, "label", "")).lower().replace("-", "_")

        # Try to get the page number from Docling's provenance info
        item_page = None
        provenance_list = getattr(item, "prov", None) or []
        if provenance_list:
            item_page = getattr(provenance_list[0], "page_no", None)

        # ── Is this item a heading? ──
        # If yes: save everything collected so far, then start a new section
        is_heading = any(heading_label in item_label for heading_label in HEADING_LABELS)

        if is_heading:
            save_buffer_as_chunk()   # save what we have so far
            buffer          = []     # start fresh
            current_page    = None
            current_heading = item_text.strip()
            current_type    = "text"
            continue  # headings themselves are not added to chunks

        # Skip empty items
        if not item_text.strip():
            continue

        # ── Set the chunk type based on content ──
        if "table" in item_label:
            current_type = "table"
        elif "code" in item_label:
            current_type = "code"

        # Record the page number from the first item in this buffer
        if current_page is None:
            current_page = item_page

        buffer.append(item_text.strip())

        # ── Is the buffer big enough? Save it as a chunk ──
        total_chars = sum(len(t) for t in buffer)
        if total_chars >= MAX_CHUNK_SIZE:
            save_buffer_as_chunk()
            buffer       = []
            current_page = None
            current_type = "text"

    # Save any remaining text in the buffer
    save_buffer_as_chunk()

    logger.info("'%s' → %d chunks (collection=%s)", source_filename, len(chunks), collection)
    return chunks


# ─────────────────────────────────────────────
# SAVE CHUNKS TO QDRANT
# After chunking, we embed each chunk and save it to Qdrant.
# ─────────────────────────────────────────────

def _save_chunks_to_qdrant(chunks):
    """
    Convert chunks to vectors and store them in the Qdrant vector database.
    Returns the number of chunks saved.

    Each chunk becomes a "point" in Qdrant with:
    - A unique ID (UUID)
    - A vector (the embedding of the chunk text)
    - A payload (all the metadata: source file, collection, page, etc.)
    """
    from qdrant_client import models

    if not chunks:
        return 0

    client = _get_qdrant_client()

    # Step 1: Extract just the text from each chunk for embedding
    text_list = [chunk["text"] for chunk in chunks]

    # Step 2: Convert all texts to vectors
    embedding_vectors = embed_texts(text_list)

    # Step 3: Build Qdrant PointStruct objects
    points_to_save = []

    for chunk, vector in zip(chunks, embedding_vectors):
        # Create a unique ID for this point
        unique_id = str(uuid.uuid4())

        # The payload holds all chunk data (text + metadata)
        payload = dict(chunk)  # copy all fields from the chunk dict

        point = models.PointStruct(
            id=unique_id,
            vector=vector,
            payload=payload,
        )
        points_to_save.append(point)

    # Step 4: Upload to Qdrant in batches of 200 (to avoid timeouts)
    batch_size = 200
    for start_index in range(0, len(points_to_save), batch_size):
        batch = points_to_save[start_index : start_index + batch_size]
        client.upsert(collection_name=QDRANT_COLLECTION, points=batch)

    logger.info("Saved %d chunks to Qdrant collection '%s'", len(points_to_save), QDRANT_COLLECTION)
    return len(points_to_save)


# ─────────────────────────────────────────────
# DELETE DOCUMENT VECTORS
# When a document is deleted, we also remove its chunks from Qdrant.
# ─────────────────────────────────────────────

def delete_document_vectors(document_id):
    """
    Delete all Qdrant chunks that belong to a specific document.
    Uses the document_id stored in the chunk's payload to find them.
    Returns how many chunks were deleted.
    """
    from qdrant_client import models

    client = _get_qdrant_client()

    # Step 1: Find all chunks with this document_id
    scroll_result = client.scroll(
        collection_name=QDRANT_COLLECTION,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id),
                )
            ]
        ),
        limit=10000,         # get up to 10,000 chunks at once
        with_payload=False,  # we only need the IDs, not the full data
        with_vectors=False,
    )

    # scroll_result is a tuple: (list_of_points, next_page_offset)
    found_points = scroll_result[0]
    point_ids = [point.id for point in found_points]

    # Step 2: Delete them all
    if point_ids:
        client.delete(
            collection_name=QDRANT_COLLECTION,
            points_selector=models.PointIdsList(points=point_ids),
        )
        logger.info("Deleted %d chunks for document_id=%d", len(point_ids), document_id)

    return len(point_ids)


# ─────────────────────────────────────────────
# UPDATE DOCUMENT STATUS IN MYSQL
# ─────────────────────────────────────────────

def _update_document_status(conn, document_id, status, chunk_count=None):
    """
    Update the document's status in the MySQL database.

    status      — "processing", "completed", or "failed"
    chunk_count — how many chunks were created (only set when status="completed")
    """
    cursor = conn.cursor()

    if chunk_count is not None:
        # Update status, chunk count, and timestamp all at once
        cursor.execute(
            """
            UPDATE documents
            SET status = %s, chunk_count = %s, ingested_at = NOW(), qdrant_collection = %s
            WHERE id = %s
            """,
            (status, chunk_count, QDRANT_COLLECTION, document_id),
        )
    else:
        # Just update the status
        cursor.execute(
            "UPDATE documents SET status = %s WHERE id = %s",
            (status, document_id),
        )

    conn.commit()
    cursor.close()


# ─────────────────────────────────────────────
# MAIN INGESTION FUNCTION
# This is the function that ties everything together.
# Called for each document that needs to be ingested.
# ─────────────────────────────────────────────

def ingest_document(document_id, conn):
    """
    Run the full ingestion pipeline for one document.

    Steps:
      1. Look up the document record in MySQL
      2. Mark it as "processing"
      3. Parse + chunk the file (CSV or document)
      4. Embed the chunks and save them to Qdrant
      5. Mark it as "completed" in MySQL

    If anything goes wrong, mark it as "failed".
    The database connection is closed at the end.
    """
    try:
        # ── Step 1: Get the document record from MySQL ──
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM documents WHERE id = %s", (document_id,))
        document_record = cursor.fetchone()
        cursor.close()

        if document_record is None:
            logger.error("Document ID %d not found in the database", document_id)
            return

        # ── Step 2: Mark the document as "processing" ──
        _update_document_status(conn, document_id, "processing")

        try:
            file_path = document_record["file_path"]

            # Check the file actually exists on disk
            if not Path(file_path).exists():
                raise FileNotFoundError(f"File not found on disk: {file_path}")

            logger.info("Starting ingestion for document %d: %s", document_id, file_path)

            # ── Step 3: Parse and chunk the document ──
            # CSV files are handled differently from PDF/DOCX/MD files
            if file_path.lower().endswith(".csv"):
                chunks = _chunk_csv_file(
                    file_path=file_path,
                    source_filename=document_record["original_filename"],
                    collection=document_record["collection"],
                    document_id=document_id,
                )
            else:
                parsed_document = _parse_document_with_docling(file_path)
                chunks = _chunk_document(
                    parsed_doc=parsed_document,
                    source_filename=document_record["original_filename"],
                    collection=document_record["collection"],
                    document_id=document_id,
                )

            if not chunks:
                raise ValueError("No chunks were created from the document")

            # ── Step 4: Save chunks to Qdrant ──
            number_of_chunks = _save_chunks_to_qdrant(chunks)

            # ── Step 5: Mark as completed in MySQL ──
            _update_document_status(conn, document_id, "completed", number_of_chunks)

            logger.info(
                "Ingestion complete for document %d — %d chunks saved",
                document_id, number_of_chunks
            )

        except Exception as error:
            logger.error("Ingestion failed for document %d: %s", document_id, error, exc_info=True)
            _update_document_status(conn, document_id, "failed")

    finally:
        # Always close the database connection when done
        try:
            conn.close()
        except Exception:
            pass


# ─────────────────────────────────────────────
# INGEST FROM FILE PATH (used by CLI script)
# ─────────────────────────────────────────────

def ingest_file_path(file_path, collection, original_filename, uploaded_by_user_id, conn):
    """
    Create a new document record in MySQL and immediately start ingesting it.
    Used by the CLI script: scripts/ingest_documents.py

    Returns the new document ID.
    """
    # Get the file size in bytes
    file_size = Path(file_path).stat().st_size if Path(file_path).exists() else 0

    # Get just the filename from the full path (e.g. "annual_report.pdf")
    filename = Path(file_path).name

    # Insert a new record into the documents table
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        INSERT INTO documents
            (filename, original_filename, collection, file_path, file_size,
             status, qdrant_collection, uploaded_by)
        VALUES (%s, %s, %s, %s, %s, 'pending', %s, %s)
        """,
        (filename, original_filename, collection, file_path,
         file_size, QDRANT_COLLECTION, uploaded_by_user_id),
    )
    conn.commit()
    new_document_id = cursor.lastrowid
    cursor.close()

    # Run the full ingestion pipeline
    ingest_document(new_document_id, conn)

    return new_document_id
