from typing import Optional
from pydantic import BaseModel, Field


# ---------- Documents ----------

class DocumentMetadata(BaseModel):
    doc_id: str
    filename: str
    company_id: str
    num_chunks: int
    file_type: str
    uploaded_at: str


class DocumentUploadResponse(BaseModel):
    doc_id: str
    filename: str
    company_id: str
    num_chunks: int
    extracted_text_preview: str = Field(
        ..., description="First ~500 characters of extracted text, for a quick sanity check"
    )


class DocumentDetail(BaseModel):
    doc_id: str
    filename: str
    company_id: str
    full_text: str
    num_chunks: int


class SearchRequest(BaseModel):
    query: str
    company_id: Optional[str] = None
    top_k: int = 5


class SearchResultChunk(BaseModel):
    doc_id: str
    filename: str
    chunk_index: int
    text: str
    similarity_score: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResultChunk]


# ---------- Knowledge base ----------

class KnowledgeBaseStats(BaseModel):
    total_documents: int
    total_chunks: int
    companies: dict[str, int] = Field(
        ..., description="Mapping of company_id -> number of documents"
    )


# ---------- Q&A ----------

class QARequest(BaseModel):
    question: str
    company_id: Optional[str] = None
    top_k: Optional[int] = None


class QASource(BaseModel):
    doc_id: str
    filename: str
    chunk_index: int
    excerpt: str


class QAResponse(BaseModel):
    question: str
    answer: str
    sources: list[QASource]


# ---------- Meetings ----------

class MeetingUploadResponse(BaseModel):
    meeting_id: str
    title: str
    company_id: str
    transcript: str
    summary: str
    action_items: list[str]
    deadlines_mentioned: list[str]


class MeetingDetail(BaseModel):
    meeting_id: str
    title: str
    company_id: str
    transcript: str
    summary: str
    action_items: list[str]
    deadlines_mentioned: list[str]
    uploaded_at: str


class MeetingListItem(BaseModel):
    meeting_id: str
    title: str
    company_id: str
    uploaded_at: str
