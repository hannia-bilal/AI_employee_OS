"""
Vector store for the company knowledge base.

Uses ChromaDB (persisted to disk) with a local sentence-transformers embedding model,
so no external API calls (or cost) are required just to index/search documents.

Two collections are maintained:
  - "documents": chunks from ingested documents (contracts, reports, policies, etc.)
  - "meetings":  chunks from meeting transcripts, so meetings are also askable via /qa/ask
"""

from typing import Optional

import chromadb
from chromadb.utils import embedding_functions

from app.config import settings

_client = None
_documents_collection = None
_meetings_collection = None


def _get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
    return _client


def _get_embedding_function():
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=settings.EMBEDDING_MODEL
    )


def get_documents_collection():
    global _documents_collection
    if _documents_collection is None:
        _documents_collection = _get_client().get_or_create_collection(
            name="documents", embedding_function=_get_embedding_function()
        )
    return _documents_collection


def get_meetings_collection():
    global _meetings_collection
    if _meetings_collection is None:
        _meetings_collection = _get_client().get_or_create_collection(
            name="meetings", embedding_function=_get_embedding_function()
        )
    return _meetings_collection


def add_chunks(
    collection_name: str,
    doc_id: str,
    filename: str,
    company_id: str,
    chunks: list[str],
    extra_metadata: Optional[dict] = None,
) -> None:
    """Embed and store a list of text chunks for a given document/meeting."""
    collection = get_documents_collection() if collection_name == "documents" else get_meetings_collection()

    ids = [f"{doc_id}::chunk_{i}" for i in range(len(chunks))]
    metadatas = []
    for i in range(len(chunks)):
        meta = {
            "doc_id": doc_id,
            "filename": filename,
            "company_id": company_id or "default",
            "chunk_index": i,
        }
        if extra_metadata:
            meta.update(extra_metadata)
        metadatas.append(meta)

    collection.add(ids=ids, documents=chunks, metadatas=metadatas)


def query(
    collection_name: str,
    query_text: str,
    top_k: int = 5,
    company_id: Optional[str] = None,
) -> list[dict]:
    """Semantic search. Returns list of {doc_id, filename, chunk_index, text, similarity_score}."""
    collection = get_documents_collection() if collection_name == "documents" else get_meetings_collection()

    where_filter = {"company_id": company_id} if company_id else None

    results = collection.query(
        query_texts=[query_text],
        n_results=top_k,
        where=where_filter,
    )

    output = []
    if not results["ids"] or not results["ids"][0]:
        return output

    for i in range(len(results["ids"][0])):
        metadata = results["metadatas"][0][i]
        distance = results["distances"][0][i] if results.get("distances") else None
        # Convert Chroma's distance (lower = more similar) to an intuitive similarity score (0-1, higher = better)
        similarity_score = round(1 / (1 + distance), 4) if distance is not None else 0.0

        output.append(
            {
                "doc_id": metadata["doc_id"],
                "filename": metadata["filename"],
                "chunk_index": metadata["chunk_index"],
                "text": results["documents"][0][i],
                "similarity_score": similarity_score,
            }
        )

    return output


def delete_document(collection_name: str, doc_id: str) -> None:
    collection = get_documents_collection() if collection_name == "documents" else get_meetings_collection()
    collection.delete(where={"doc_id": doc_id})


def get_stats(collection_name: str) -> dict:
    """Returns {total_chunks, documents: {doc_id: {filename, company_id, num_chunks}}}"""
    collection = get_documents_collection() if collection_name == "documents" else get_meetings_collection()

    all_items = collection.get()
    documents: dict = {}

    for metadata in all_items.get("metadatas", []):
        doc_id = metadata["doc_id"]
        if doc_id not in documents:
            documents[doc_id] = {
                "filename": metadata["filename"],
                "company_id": metadata["company_id"],
                "num_chunks": 0,
            }
        documents[doc_id]["num_chunks"] += 1

    return {
        "total_chunks": len(all_items.get("ids", [])),
        "documents": documents,
    }
