"""
Document Q&A: retrieves relevant chunks from the vector store (across both documents
and meeting transcripts) and asks Claude to answer strictly from that context, citing
which source each part of the answer came from.
"""

import anthropic

from app.config import settings
from app.services import vector_store

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not settings.ANTHROPIC_API_KEY:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file to use Q&A / summarization."
            )
        _client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    return _client


SYSTEM_PROMPT = """You are the Document & Meeting Intelligence assistant for a company's internal \
knowledge base. Answer the user's question using ONLY the provided context excerpts below.

Rules:
- If the answer is not contained in the context, say clearly that you could not find it in the \
available documents/meetings. Do not make anything up.
- Be concise and direct.
- When you state a fact, mention which source it came from (by filename), e.g. "(from contract.pdf)".
"""


def answer_question(question: str, company_id: str | None = None, top_k: int | None = None) -> dict:
    """
    Returns {answer: str, sources: [{doc_id, filename, chunk_index, excerpt}]}
    """
    top_k = top_k or settings.QA_TOP_K

    doc_results = vector_store.query("documents", question, top_k=top_k, company_id=company_id)
    meeting_results = vector_store.query("meetings", question, top_k=top_k, company_id=company_id)

    all_results = sorted(
        doc_results + meeting_results, key=lambda r: r["similarity_score"], reverse=True
    )[:top_k]

    if not all_results:
        return {
            "answer": (
                "I couldn't find anything relevant in the knowledge base to answer that. "
                "Try uploading the relevant document or meeting first."
            ),
            "sources": [],
        }

    context_blocks = []
    for r in all_results:
        context_blocks.append(
            f"[Source: {r['filename']} | chunk #{r['chunk_index']}]\n{r['text']}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    user_message = f"Context:\n\n{context_text}\n\n---\n\nQuestion: {question}"

    client = _get_client()
    response = client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    answer_text = "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    )

    sources = [
        {
            "doc_id": r["doc_id"],
            "filename": r["filename"],
            "chunk_index": r["chunk_index"],
            "excerpt": r["text"][:300],
        }
        for r in all_results
    ]

    return {"answer": answer_text.strip(), "sources": sources}
