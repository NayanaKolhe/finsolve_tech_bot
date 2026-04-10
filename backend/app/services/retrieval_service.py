# retrieval_service.py
#
# This file searches the Qdrant vector database for document chunks
# that are relevant to the user's question.
#
# It uses two types of filtering:
#   1. RBAC filter  — only return chunks the user's role is allowed to see
#   2. Vector search — find chunks that are semantically similar to the question
#
# If the query contains an employee ID (e.g. FINEMP1011), we also add a
# text filter so Qdrant looks for that exact ID in the chunk text.

import logging
import re

from app.services.ingestion_service import (
    QDRANT_COLLECTION,
    embed_texts,
    _get_qdrant_client,
)

logger = logging.getLogger(__name__)

# Pattern to detect employee IDs like FINEMP1011, HRMEMP202, etc.
EMPLOYEE_ID_PATTERN = re.compile(r'\b([A-Z]+EMP\d+)\b', re.IGNORECASE)


def retrieve_chunks(query_text, allowed_collections, user_role, top_k=5):
    """
    Search Qdrant for document chunks relevant to the user's question.

    Steps:
      1. Convert the question into a vector (embedding)
      2. Build a filter so only allowed collections and roles are searched
      3. If the question has an employee ID, add an exact-text filter
      4. Run the vector search and return the top results

    query_text          — the user's question as a string
    allowed_collections — list of collections this user can access (from RBAC)
    user_role           — the user's role, e.g. "finance"
    top_k               — how many results to return (default: 5)
    """
    from qdrant_client import models

    client = _get_qdrant_client()

    # ── Step 1: Turn the question into a vector ──
    # An embedding is a list of numbers that represents the meaning of the text.
    # Similar questions will have similar embeddings.
    query_vectors = embed_texts([query_text])

    if not query_vectors:
        logger.error("Could not embed the query")
        return []

    query_vector = query_vectors[0]  # We only sent one text, so take the first result

    # ── Step 2: Build the RBAC filter ──
    # This filter tells Qdrant: only return chunks where:
    #   - the chunk's collection is in the user's allowed list
    #   - the chunk's access_roles includes the user's role
    filter_conditions = [
        models.FieldCondition(
            key="collection",
            match=models.MatchAny(any=allowed_collections),
        ),
        models.FieldCondition(
            key="access_roles",
            match=models.MatchAny(any=[user_role]),
        ),
    ]

    # ── Step 3: Check if query contains an employee ID ──
    # Semantic search is bad at exact ID lookups.
    # If the user asks about "FINEMP1011", we add a text filter
    # so Qdrant only returns chunks that actually contain that ID.
    employee_id_match = EMPLOYEE_ID_PATTERN.search(query_text)

    if employee_id_match:
        employee_id = employee_id_match.group(1).upper()
        logger.info("Employee ID detected in query: %s — adding text filter", employee_id)

        filter_conditions.append(
            models.FieldCondition(
                key="text",
                match=models.MatchText(text=employee_id),
            )
        )

    # Combine all filter conditions into one filter object
    search_filter = models.Filter(must=filter_conditions)

    # ── Step 4: Run the vector search ──
    try:
        search_results = client.search(
            collection_name=QDRANT_COLLECTION,
            query_vector=query_vector,
            query_filter=search_filter,
            limit=top_k,
            with_payload=True,   # include the chunk text and metadata in results
        )
    except Exception as error:
        logger.error("Qdrant search error: %s", error)
        return []

    # ── Step 5: Format the results into a clean list ──
    chunks = []
    for hit in search_results:
        chunk = {
            "id":      str(hit.id),
            "score":   hit.score,          # how relevant this chunk is (0 to 1)
            "payload": hit.payload or {},  # the chunk text and metadata
        }
        chunks.append(chunk)

    logger.info(
        "Found %d chunks for role=%s, collections=%s",
        len(chunks), user_role, allowed_collections
    )

    return chunks


def build_source_references(chunks):
    """
    Convert retrieved chunks into a list of source references
    to show the user where the answer came from.

    Deduplicates by (document name, page) so the same page
    doesn't appear twice in the sources list.
    """
    seen_sources = set()   # keeps track of (document, page) pairs we already added
    source_list = []

    for chunk in chunks:
        payload = chunk.get("payload", {})

        document_name = payload.get("source_document", "Unknown")
        page_number   = payload.get("page_number", None)
        section       = payload.get("section_title", "")
        collection    = payload.get("collection", "")
        score         = chunk.get("score", None)

        # Only add this source if we haven't seen this (document, page) before
        source_key = (document_name, page_number)
        if source_key not in seen_sources:
            seen_sources.add(source_key)

            source_list.append({
                "document":   document_name,
                "page":       page_number,
                "section":    section,
                "collection": collection,
                "score":      round(score, 4) if score is not None else None,
            })

    return source_list


def retrieve_all_collections(query_text, top_k=10):
    """
    Search all chunks without any RBAC filter.
    This is only used by admin tools and evaluation — never by regular users.
    """
    from qdrant_client import models

    client = _get_qdrant_client()

    query_vectors = embed_texts([query_text])
    if not query_vectors:
        return []

    try:
        search_results = client.search(
            collection_name=QDRANT_COLLECTION,
            query_vector=query_vectors[0],
            limit=top_k,
            with_payload=True,
        )
        return [
            {"id": str(hit.id), "score": hit.score, "payload": hit.payload or {}}
            for hit in search_results
        ]
    except Exception as error:
        logger.error("Unrestricted search error: %s", error)
        return []
