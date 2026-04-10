from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    collection: str = "general"


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=False)

    id: int
    filename: str
    original_filename: str
    collection: str
    file_size: int
    status: str
    qdrant_collection: Optional[str] = None
    chunk_count: Optional[int] = None
    ingested_at: Optional[datetime] = None
    uploaded_by: Optional[int] = None
    created_at: datetime

    @classmethod
    def from_document(cls, doc) -> "DocumentResponse":
        return cls(
            id=doc.id,
            filename=doc.filename,
            original_filename=doc.original_filename,
            collection=doc.collection,
            file_size=doc.file_size,
            status=doc.status,
            qdrant_collection=doc.qdrant_collection,
            chunk_count=doc.chunk_count,
            ingested_at=doc.ingested_at,
            uploaded_by=doc.uploaded_by,
            created_at=doc.created_at,
        )


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=False)

    id: int
    filename: str
    status: str
    chunk_count: Optional[int] = None
    ingested_at: Optional[datetime] = None
    message: str = ""


class DocumentListResponse(BaseModel):
    total: int
    documents: List[DocumentResponse]
