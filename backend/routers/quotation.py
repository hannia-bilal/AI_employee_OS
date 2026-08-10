from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
import os
from database import get_db
from models.quotation import Quotation
from schemas.modules import QuotationCreate, QuotationResponse

router = APIRouter(prefix="/api/quotations", tags=["Quotations"])

@router.get("/", response_model=List[QuotationResponse])
def get_quotations(db: Session = Depends(get_db)):
    return db.query(Quotation).all()

@router.post("/", response_model=QuotationResponse)
def create_quotation(quotation: QuotationCreate, db: Session = Depends(get_db)):
    db_quotation = Quotation(**quotation.model_dump())
    db.add(db_quotation)
    db.commit()
    db.refresh(db_quotation)
    return db_quotation

@router.get("/{quotation_id}", response_model=QuotationResponse)
def get_quotation(quotation_id: str, db: Session = Depends(get_db)):
    quotation = db.query(Quotation).filter(Quotation.id == quotation_id).first()
    if not quotation:
        raise HTTPException(status_code=404, detail="Quotation not found")
    return quotation

@router.get("/{quotation_id}/pdf")
def download_quotation_pdf(quotation_id: str, db: Session = Depends(get_db)):
    quotation = db.query(Quotation).filter(Quotation.id == quotation_id).first()
    if not quotation:
        raise HTTPException(status_code=404, detail="Quotation not found")
    pdf_dir = os.getenv("QUOTATION_PDF_DIR", "generated_pdfs")
    pdf_path = os.path.join(pdf_dir, f"{quotation.id}.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF not found for this quotation. It may have been generated before this endpoint existed — recreate the quotation to regenerate it.")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"{quotation.id}.pdf")
