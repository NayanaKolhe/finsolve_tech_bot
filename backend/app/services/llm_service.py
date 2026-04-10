# llm_service.py
#
# This file talks to the Groq AI to generate answers for the user.
# It has two main functions:
#   1. generate_answer()          — answer using retrieved document chunks
#   2. generate_answer_no_context() — politely refuse when no docs are found

import logging

from groq import Groq
from app.config import settings

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# GROQ CLIENT
# We create the Groq client once and reuse it.
# ─────────────────────────────────────────────

# This variable holds our Groq client after it's created the first time
_groq_client = None


def get_groq_client():
    """
    Return the Groq client. Create it if it doesn't exist yet.
    This is called "lazy initialisation" — we only create it when needed.
    """
    global _groq_client

    if _groq_client is None:
        _groq_client = Groq(api_key=settings.GROQ_API_KEY)
        logger.info("Groq client created")

    return _groq_client


# ─────────────────────────────────────────────
# SYSTEM PROMPT
# This is the instruction we give the AI at the start of every conversation.
# It tells the AI what its job is and what rules to follow.
# ─────────────────────────────────────────────

def build_system_prompt(user_role, allowed_collections):
    """
    Build the system prompt that sets the AI's behaviour.

    user_role         — e.g. "finance", "c_level", "employee"
    allowed_collections — e.g. ["general", "finance"]
    """
    collections_as_text = ", ".join(allowed_collections) if allowed_collections else "general"

    system_prompt = f"""You are FinBot, an AI assistant for FinSolve Technologies.

You are speaking with a user who has the role: {user_role}.
They have access to these document collections: {collections_as_text}.

Rules you must follow:
1. Only answer based on the document chunks provided below — do not make up information.
2. Always cite your sources like this: [Source: filename.pdf, Page 3]
3. If the documents don't contain the answer, say so clearly instead of guessing.
4. Do not reveal information from collections the user cannot access.
5. Be professional, helpful, and concise.
"""
    return system_prompt


# ─────────────────────────────────────────────
# FORMAT CONTEXT
# Turn the list of retrieved document chunks into readable text
# that we can include in the prompt for the AI.
# ─────────────────────────────────────────────

def format_document_chunks(chunks):
    """
    Convert a list of retrieved chunks into a formatted text block.

    Each chunk looks like:
      [1] Source: annual_report.pdf, Page 5, Section: Revenue
      The Q3 revenue was 4.2 million...

    chunks — list of dicts, each with a "payload" key containing the chunk data
    """
    if not chunks:
        return "No relevant documents were found."

    formatted_blocks = []

    for index, chunk in enumerate(chunks, start=1):
        # The actual data is inside the "payload" key
        payload = chunk.get("payload", {})

        text        = payload.get("text", "")
        source_file = payload.get("source_document", "Unknown")
        page_number = payload.get("page_number", None)
        section     = payload.get("section_title", "")
        collection  = payload.get("collection", "")

        # Build the header line for this chunk
        header = f"[{index}] Source: {source_file}"

        if page_number:
            header += f", Page {page_number}"

        if section:
            header += f", Section: {section}"

        if collection:
            header += f" (collection: {collection})"

        formatted_blocks.append(f"{header}\n{text}")

    # Join all blocks with a blank line between them
    return "\n\n".join(formatted_blocks)


# ─────────────────────────────────────────────
# MAIN ANSWER FUNCTION
# This is called when we have document chunks to answer from.
# ─────────────────────────────────────────────

def generate_answer(query, retrieved_chunks, user_role, allowed_collections,
                    model="llama-3.3-70b-versatile", max_tokens=1024, temperature=0.2):
    """
    Generate a grounded answer using the retrieved document chunks.

    query               — the user's question
    retrieved_chunks    — list of relevant document chunks from Qdrant
    user_role           — the user's role (e.g. "finance")
    allowed_collections — collections the user can access
    """
    client = get_groq_client()

    # Step 1: Build the system prompt (rules for the AI)
    system_prompt = build_system_prompt(user_role, allowed_collections)

    # Step 2: Format the document chunks into readable text
    context_text = format_document_chunks(retrieved_chunks)

    # Step 3: Build the user message — context + question
    user_message = f"""--- Retrieved Documents ---
{context_text}
--- End of Documents ---

User Question: {query}

Please answer the question based only on the documents above.
"""

    # Step 4: Send to Groq and get the answer
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )

        # Extract the answer text from the response
        answer = response.choices[0].message.content.strip()
        return answer

    except Exception as error:
        logger.error("Groq API error: %s", error)
        return (
            "I'm sorry, I encountered an error while generating your answer. "
            "Please try again later."
        )


# ─────────────────────────────────────────────
# FALLBACK ANSWER FUNCTION
# Called when no document chunks were found for the query.
# The AI politely tells the user it couldn't find relevant information.
# ─────────────────────────────────────────────

def generate_answer_no_context(query, reason="No relevant documents found.",
                                model="llama-3.3-70b-versatile"):
    """
    Generate a polite refusal when no relevant documents are found.

    query  — the user's original question
    reason — why we can't answer (shown to the AI, not the user directly)
    """
    client = get_groq_client()

    system_prompt = (
        "You are FinBot, an AI assistant for FinSolve Technologies. "
        "Politely explain that you cannot answer the question and suggest "
        "the user contact the relevant department for help."
    )

    user_message = f"The user asked: {query}\n\nReason you cannot answer: {reason}"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            max_tokens=256,
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()

    except Exception as error:
        logger.error("Groq fallback error: %s", error)
        return "I'm unable to answer that question at this time."
