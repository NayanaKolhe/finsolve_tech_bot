"""
CLI script to ingest documents from a local data/ folder into Qdrant.

Usage (from the backend/ directory):
    python scripts/ingest_documents.py --dir ./data --collection general
    python scripts/ingest_documents.py --dir ./data/finance --collection finance --user-id 1

Arguments:
    --dir          Path to directory containing documents (default: ./data)
    --collection   Target collection: general | finance | engineering | marketing
    --user-id      ID of the user to record as uploader (default: 1)
    --extensions   Comma-separated list of file extensions to process
                   (default: .pdf,.md,.txt,.docx)
    --dry-run      List files that would be ingested without processing them
"""
from __future__ import annotations

import argparse
import sys
import os
from pathlib import Path

# Allow imports from the project root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".txt", ".docx", ".pptx", ".xlsx", ".csv"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest documents from a directory into FinBot's Qdrant vector store."
    )
    parser.add_argument(
        "--dir",
        type=str,
        default="./data",
        help="Directory containing documents to ingest (default: ./data)",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="general",
        choices=["general", "finance", "engineering", "marketing", "hr"],
        help="Target Qdrant collection (default: general)",
    )
    parser.add_argument(
        "--user-id",
        type=int,
        default=1,
        dest="user_id",
        help="ID of the uploader user in the database (default: 1)",
    )
    parser.add_argument(
        "--extensions",
        type=str,
        default=".pdf,.md,.txt,.docx",
        help="Comma-separated file extensions to process (default: .pdf,.md,.txt,.docx)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be ingested without actually processing them",
    )
    return parser.parse_args()


def find_files(directory: str, extensions: set) -> list:
    """Recursively find all files with the given extensions."""
    base = Path(directory)
    if not base.exists():
        print(f"ERROR: Directory '{directory}' does not exist.")
        sys.exit(1)

    files = []
    for ext in extensions:
        files.extend(base.rglob(f"*{ext}"))

    return sorted(files)


def main() -> None:
    args = parse_args()

    extensions = {
        ext.strip() if ext.strip().startswith(".") else f".{ext.strip()}"
        for ext in args.extensions.split(",")
    }
    extensions = extensions & SUPPORTED_EXTENSIONS  # Restrict to supported types

    print(f"Scanning directory: {args.dir}")
    print(f"Collection: {args.collection}")
    print(f"Extensions: {extensions}")
    print()

    files = find_files(args.dir, extensions)

    if not files:
        print("No matching files found.")
        return

    print(f"Found {len(files)} file(s):")
    for f in files:
        print(f"  {f}")

    if args.dry_run:
        print("\n[Dry run] No files were ingested.")
        return

    print(f"\nStarting ingestion for user_id={args.user_id}...")

    from app.database import create_tables, get_raw_connection
    from app.services.ingestion_service import ingest_file_path

    create_tables()

    success = 0
    failed = 0

    for file_path in files:
        print(f"\nIngesting: {file_path.name}")
        conn = get_raw_connection()
        try:
            doc_id = ingest_file_path(
                file_path=str(file_path),
                collection=args.collection,
                original_filename=file_path.name,
                uploaded_by_user_id=args.user_id,
                conn=conn,
            )
            print(f"  OK – document_id={doc_id}")
            success += 1
        except Exception as exc:
            print(f"  FAILED – {exc}")
            failed += 1
            try:
                conn.close()
            except Exception:
                pass

    print(f"\n{'='*50}")
    print(f"Ingestion complete. Success: {success}, Failed: {failed}")


if __name__ == "__main__":
    main()
