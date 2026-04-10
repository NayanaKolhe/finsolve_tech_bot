from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Document:
    id: int
    filename: str
    original_filename: str
    collection: str
    file_path: str
    file_size: int
    status: str
    qdrant_collection: Optional[str]
    chunk_count: Optional[int]
    ingested_at: Optional[datetime]
    uploaded_by: Optional[int]
    created_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "Document":
        return cls(**{k: row[k] for k in cls.__dataclass_fields__})
