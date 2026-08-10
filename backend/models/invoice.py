"""
AI Employee OS - Invoice Models
"""
from sqlalchemy import Column, String, Text, DateTime, Float, JSON
from datetime import datetime, timezone
from database import Base

class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(String(50), primary_key=True, index=True)
    client_name = Column(String(100), nullable=False)
    client_email = Column(String(100), nullable=True)
    quotation_id = Column(String(50), nullable=True)  # optional link back to the Quotation it came from
    subtotal = Column(Float, default=0.0)
    discount_percent = Column(Float, default=0.0)
    tax_percent = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    amount_paid = Column(Float, default=0.0)
    payment_status = Column(String(50), default="unpaid")  # unpaid, partial, paid, overdue
    due_date = Column(DateTime, nullable=True)
    line_items = Column(JSON, default=list)  # list of dicts with description, quantity, unit_price, line_total
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
