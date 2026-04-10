from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    document: str
    page: Optional[int] = None
    section: Optional[str] = None
    collection: Optional[str] = None
    score: Optional[float] = None


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceReference] = []
    route: str
    collections_searched: List[str] = []
    guardrail_triggered: bool = False
    guardrail_message: Optional[str] = None
    user_role: str
    accessible_collections: List[str] = []


class EvalRequest(BaseModel):
    dataset_path: Optional[str] = None  # defaults to tests/eval_dataset.json


class EvalResponse(BaseModel):
    faithfulness: Optional[float] = None
    answer_relevancy: Optional[float] = None
    context_precision: Optional[float] = None
    context_recall: Optional[float] = None
    answer_correctness: Optional[float] = None
    num_samples: int = 0
    error: Optional[str] = None


class AdminStatsResponse(BaseModel):
    total_users: int
    total_documents: int
    total_queries: int
    queries_per_user: List[dict]
    documents_by_collection: dict
    documents_by_status: dict
