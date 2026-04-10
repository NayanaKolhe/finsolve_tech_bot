"""
Chat router – the core RAG Q&A endpoint.

POST /chat
"""
from __future__ import annotations

import json
import logging
import time
from typing import List

from fastapi import APIRouter, Depends

from app.core.rbac import get_allowed_collections
from app.database import get_db
from app.models.user import User
from app.schemas.query import ChatRequest, ChatResponse, SourceReference
from app.services.auth_service import get_current_active_user
from app.services.guardrails_service import (
    citation_check,
    increment_query_count,
    run_input_guardrails,
)
from app.services.llm_service import generate_answer, generate_answer_no_context
from app.services.retrieval_service import build_source_references, retrieve_chunks
from app.services.routing_service import get_collections_for_route, get_primary_collection_for_route, route_query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    summary="Ask a question to FinBot",
)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    conn=Depends(get_db),
) -> ChatResponse:
    """
    Main RAG Q&A endpoint.

    Flow:
    1. Rate limit check
    2. Input guardrails (off-topic, injection, PII)
    3. Semantic routing
    4. RBAC intersection (route collections ∩ user allowed collections)
    5. Qdrant retrieval with metadata filter
    6. LLM answer generation
    7. Output guardrails (citation check)
    8. Log query to DB
    9. Return response
    """
    start_time = time.monotonic()

    user_role = current_user.role
    accessible_collections = get_allowed_collections(user_role)

    # ------------------------------------------------------------------
    # 1. Input guardrails (includes rate limit check)
    # ------------------------------------------------------------------
    guardrail_result = run_input_guardrails(
        query=request.query,
        user_id=current_user.id,
        conn=conn,
    )

    if not guardrail_result.passed:
        latency_ms = int((time.monotonic() - start_time) * 1000)
        _log_query(
            conn=conn,
            user_id=current_user.id,
            query_text=request.query,
            route_taken="blocked",
            collections_searched=[],
            response_summary=guardrail_result.message or "",
            guardrail_triggered=True,
            guardrail_type=guardrail_result.guardrail_type,
            latency_ms=latency_ms,
        )
        return ChatResponse(
            answer=guardrail_result.message or "Request blocked by safety guardrails.",
            sources=[],
            route="blocked",
            collections_searched=[],
            guardrail_triggered=True,
            guardrail_message=guardrail_result.message,
            user_role=user_role,
            accessible_collections=accessible_collections,
        )

    # ------------------------------------------------------------------
    # 2. Semantic routing
    # ------------------------------------------------------------------
    route = route_query(request.query)
    route_collections = get_collections_for_route(route)

    # ------------------------------------------------------------------
    # 3. RBAC intersection — with strict department access check
    # ------------------------------------------------------------------
    # Find the specific department this route is targeting (e.g. "finance").
    # If the route has no specific department (general-only or cross-dept), this is None.
    primary_collection = get_primary_collection_for_route(route)

    # If the route targets a department the user cannot access, block immediately.
    # Example: engineering employee asks a finance question →
    #   primary_collection = "finance", accessible = ["general", "engineering"]
    #   → "finance" not in accessible → deny, do NOT fall back to general or engineering.
    if primary_collection and primary_collection not in accessible_collections:
        role_label = user_role.replace("_", " ").title()
        denied_msg = (
            f"Access denied. Your role ({role_label}) does not have permission to access "
            f"{primary_collection.title()} department documents. "
            f"Please contact your administrator if you need access."
        )
        _log_query(
            conn=conn,
            user_id=current_user.id,
            query_text=request.query,
            route_taken=route,
            collections_searched=[],
            response_summary=denied_msg,
            guardrail_triggered=True,
            guardrail_type="rbac_department_denied",
            latency_ms=int((time.monotonic() - start_time) * 1000),
        )
        return ChatResponse(
            answer=denied_msg,
            sources=[],
            route=route,
            collections_searched=[],
            guardrail_triggered=True,
            guardrail_message=denied_msg,
            user_role=user_role,
            accessible_collections=accessible_collections,
        )

    # Normal intersection: keep only collections the user's role is allowed to access.
    # For cross-department routes, this naturally limits results to the user's own departments.
    collections_to_search: List[str] = [
        c for c in route_collections if c in accessible_collections
    ]

    # ------------------------------------------------------------------
    # 4. Qdrant retrieval
    # ------------------------------------------------------------------
    chunks = []
    if collections_to_search:
        try:
            chunks = retrieve_chunks(
                query_text=request.query,
                allowed_collections=collections_to_search,
                user_role=user_role,
                top_k=5,
            )
        except Exception as exc:
            logger.error("Retrieval error: %s", exc)
            chunks = []

    sources = build_source_references(chunks)

    # ------------------------------------------------------------------
    # 5. LLM generation
    # ------------------------------------------------------------------
    if chunks:
        answer = generate_answer(
            query=request.query,
            retrieved_chunks=chunks,
            user_role=user_role,
            allowed_collections=collections_to_search,
        )
    else:
        answer = generate_answer_no_context(
            query=request.query,
            reason="No relevant documents found in the accessible collections.",
        )

    # ------------------------------------------------------------------
    # 6. Output guardrails
    # ------------------------------------------------------------------
    output_guardrail = citation_check(answer)
    output_guardrail_triggered = not output_guardrail.passed
    if output_guardrail_triggered:
        logger.info("Output guardrail triggered: %s", output_guardrail.message)

    # ------------------------------------------------------------------
    # 7. Increment session query count
    # ------------------------------------------------------------------
    increment_query_count(current_user.id, conn)

    # ------------------------------------------------------------------
    # 8. Log query
    # ------------------------------------------------------------------
    latency_ms = int((time.monotonic() - start_time) * 1000)
    _log_query(
        conn=conn,
        user_id=current_user.id,
        query_text=request.query,
        route_taken=route,
        collections_searched=collections_to_search,
        response_summary=answer[:500],
        guardrail_triggered=output_guardrail_triggered,
        guardrail_type=output_guardrail.guardrail_type if output_guardrail_triggered else None,
        latency_ms=latency_ms,
    )

    # ------------------------------------------------------------------
    # 9. Build and return response
    # ------------------------------------------------------------------
    source_refs = [
        SourceReference(
            document=s["document"],
            page=s.get("page"),
            section=s.get("section"),
            collection=s.get("collection"),
            score=s.get("score"),
        )
        for s in sources
    ]

    return ChatResponse(
        answer=answer,
        sources=source_refs,
        route=route,
        collections_searched=collections_to_search,
        guardrail_triggered=output_guardrail_triggered,
        guardrail_message=output_guardrail.message if output_guardrail_triggered else None,
        user_role=user_role,
        accessible_collections=accessible_collections,
    )


# Helper


def _log_query(
    conn,
    user_id: int,
    query_text: str,
    route_taken: str,
    collections_searched: List[str],
    response_summary: str,
    guardrail_triggered: bool,
    guardrail_type,
    latency_ms: int,
) -> None:
    """Persist query metadata to the query_logs table."""
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO query_logs
                (user_id, query_text, route_taken, collections_searched,
                 response_summary, guardrail_triggered, guardrail_type, latency_ms)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                query_text,
                route_taken,
                json.dumps(collections_searched),
                response_summary,
                1 if guardrail_triggered else 0,
                guardrail_type,
                latency_ms,
            ),
        )
        conn.commit()
        cursor.close()
    except Exception as exc:
        logger.error("Failed to log query: %s", exc)
        try:
            conn.rollback()
        except Exception:
            pass
