from fastapi import APIRouter

from app.models.schemas import KnowledgeBaseStats
from app.services import vector_store

router = APIRouter(prefix="/knowledge-base", tags=["Knowledge Base"])


@router.get("/stats", response_model=KnowledgeBaseStats)
async def get_stats():
    """Combined stats across ingested documents and meeting transcripts."""
    doc_stats = vector_store.get_stats("documents")
    meeting_stats = vector_store.get_stats("meetings")

    companies: dict[str, int] = {}
    for record in list(doc_stats["documents"].values()) + list(meeting_stats["documents"].values()):
        companies[record["company_id"]] = companies.get(record["company_id"], 0) + 1

    return KnowledgeBaseStats(
        total_documents=len(doc_stats["documents"]) + len(meeting_stats["documents"]),
        total_chunks=doc_stats["total_chunks"] + meeting_stats["total_chunks"],
        companies=companies,
    )


@router.get("/companies")
async def list_companies():
    doc_stats = vector_store.get_stats("documents")
    meeting_stats = vector_store.get_stats("meetings")

    companies = set()
    for record in list(doc_stats["documents"].values()) + list(meeting_stats["documents"].values()):
        companies.add(record["company_id"])

    return {"companies": sorted(companies)}
