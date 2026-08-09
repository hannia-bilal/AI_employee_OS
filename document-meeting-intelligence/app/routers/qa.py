from fastapi import APIRouter, HTTPException

from app.models.schemas import QARequest, QAResponse
from app.services import qa_service

router = APIRouter(prefix="/qa", tags=["Q&A"])


@router.post("/ask", response_model=QAResponse)
async def ask_question(request: QARequest):
    try:
        result = qa_service.answer_question(
            question=request.question,
            company_id=request.company_id,
            top_k=request.top_k,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return QAResponse(
        question=request.question,
        answer=result["answer"],
        sources=result["sources"],
    )
