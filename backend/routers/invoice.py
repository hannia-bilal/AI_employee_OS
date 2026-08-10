from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import os
from database import get_db
from models.invoice import Invoice
from schemas.modules import InvoiceCreate, InvoiceResponse

router = APIRouter(prefix="/api/invoices", tags=["Invoices"])


class PaymentStatusUpdate(BaseModel):
    payment_status: str
    amount_paid: Optional[float] = None


@router.get("/", response_model=List[InvoiceResponse])
def get_invoices(db: Session = Depends(get_db)):
    return db.query(Invoice).all()

@router.post("/", response_model=InvoiceResponse)
def create_invoice(invoice: InvoiceCreate, db: Session = Depends(get_db)):
    db_invoice = Invoice(**invoice.model_dump())
    db.add(db_invoice)
    db.commit()
    db.refresh(db_invoice)
    return db_invoice

@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: str, db: Session = Depends(get_db)):
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice

@router.patch("/{invoice_id}/payment", response_model=InvoiceResponse)
def update_payment_status(invoice_id: str, payload: PaymentStatusUpdate, db: Session = Depends(get_db)):
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    invoice.payment_status = payload.payment_status
    if payload.amount_paid is not None:
        invoice.amount_paid = payload.amount_paid
    db.commit()
    db.refresh(invoice)
    return invoice

@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(invoice_id: str, db: Session = Depends(get_db)):
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    pdf_dir = os.getenv("QUOTATION_PDF_DIR", "generated_pdfs")
    pdf_path = os.path.join(pdf_dir, f"{invoice.id}.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF not found for this invoice. It may have been generated before this endpoint existed — recreate the invoice to regenerate it.")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"{invoice.id}.pdf")
