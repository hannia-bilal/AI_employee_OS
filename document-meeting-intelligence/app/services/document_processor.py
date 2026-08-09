"""
Orchestrates turning a raw uploaded file into searchable, embedded chunks
in the knowledge base.
"""

import uuid
from datetime import datetime, timezone

from app.config import settings
from app.services import ocr_service, vector_store

# In-memory index of document metadata & full text, keyed by doc_id.
# (For a production system this would live in Postgres; kept simple/in-memory here
#  since the vector store is the real source of truth for search/QA.)
_document_registry: dict[str, dict] = {}


def chunk_text(text: str, chunk_size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split text into overlapping chunks by character count, breaking on whitespace where possible."""
    chunk_size = chunk_size or settings.CHUNK_SIZE
    overlap = overlap or settings.CHUNK_OVERLAP

    text = text.strip()
    if not text:
        return []

    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)

        # Try to break on a whitespace boundary rather than mid-word, if we're not at the end.
        if end < text_len:
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break

        start = max(end - overlap, start + 1)  # ensure forward progress

    return chunks


def process_document(file_path: str, filename: str, company_id: str) -> dict:
    """
    Full ingestion pipeline: extract text -> chunk -> embed & store -> register metadata.
    Returns the document's metadata dict (including doc_id and full_text).
    """
    full_text = ocr_service.extract_text(file_path)
    chunks = chunk_text(full_text)

    doc_id = uuid.uuid4().hex

    if chunks:
        vector_store.add_chunks(
            collection_name="documents",
            doc_id=doc_id,
            filename=filename,
            company_id=company_id,
            chunks=chunks,
        )

    record = {
        "doc_id": doc_id,
        "filename": filename,
        "company_id": company_id or "default",
        "full_text": full_text,
        "num_chunks": len(chunks),
        "file_type": filename.split(".")[-1].lower() if "." in filename else "unknown",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    _document_registry[doc_id] = record
    return record


def get_document(doc_id: str) -> dict | None:
    return _document_registry.get(doc_id)


def list_documents(company_id: str | None = None) -> list[dict]:
    docs = list(_document_registry.values())
    if company_id:
        docs = [d for d in docs if d["company_id"] == company_id]
    return docs


def delete_document(doc_id: str) -> bool:
    if doc_id not in _document_registry:
        return False
    vector_store.delete_document("documents", doc_id)
    del _document_registry[doc_id]
    return True
