from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.schemas import (
    DocumentDetail,
    DocumentMetadata,
    DocumentUploadResponse,
    SearchRequest,
    SearchResponse,
    SearchResultChunk,
)
from app.services import document_processor, vector_store
from app.utils.file_utils import save_upload_file

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    company_id: str = Form("default"),
):
    """Upload a PDF or image. Extracts text (OCR if needed), chunks it, and indexes it
    into the knowledge base so it becomes searchable and answerable via /qa/ask."""
    try:
        saved_path = save_upload_file(file, subdir="documents")
        record = document_processor.process_document(
            file_path=saved_path, filename=file.filename, company_id=company_id
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return DocumentUploadResponse(
        doc_id=record["doc_id"],
        filename=record["filename"],
        company_id=record["company_id"],
        num_chunks=record["num_chunks"],
        extracted_text_preview=record["full_text"][:500],
    )


@router.get("", response_model=list[DocumentMetadata])
async def list_documents(company_id: str | None = None):
    docs = document_processor.list_documents(company_id=company_id)
    return [
        DocumentMetadata(
            doc_id=d["doc_id"],
            filename=d["filename"],
            company_id=d["company_id"],
            num_chunks=d["num_chunks"],
            file_type=d["file_type"],
            uploaded_at=d["uploaded_at"],
        )
        for d in docs
    ]


@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: str):
    doc = document_processor.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentDetail(
        doc_id=doc["doc_id"],
        filename=doc["filename"],
        company_id=doc["company_id"],
        full_text=doc["full_text"],
        num_chunks=doc["num_chunks"],
    )


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    deleted = document_processor.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "doc_id": doc_id}


@router.post("/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    results = vector_store.query(
        "documents", request.query, top_k=request.top_k, company_id=request.company_id
    )
    return SearchResponse(
        query=request.query,
        results=[SearchResultChunk(**r) for r in results],
    )
