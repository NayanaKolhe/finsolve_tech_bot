from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class QueryLog:
    id: int
    user_id: int
    query_text: str
    route_taken: Optional[str]
    collections_searched: Optional[str]
    response_summary: Optional[str]
    guardrail_triggered: bool
    guardrail_type: Optional[str]
    latency_ms: Optional[int]
    created_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "QueryLog":
        return cls(**{k: row[k] for k in cls.__dataclass_fields__})
