
from datetime import datetime, timedelta, timezone
import os
import uuid

from tools.base_tool import BaseTool, ToolResult, ToolParameter
from database import SessionLocal
from models.quotation import Quotation
from models.invoice import Invoice
from services.quotation_calculations import calculate_totals, calculate_line_totals
from services.quotation_item_parser import parse_items_text, has_missing_prices
from services.quotation_pdf_service import generate_document_pdf

PDF_OUTPUT_DIR = os.getenv("QUOTATION_PDF_DIR", "generated_pdfs")
os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

DEFAULT_TAX_PERCENT = 16.0  # Pakistan GST default, matches the original mock


def _resolve_items(items_param) -> tuple[list[dict], bool]:
    """
    Accepts `items` either as the free-text string the AI currently sends
    (e.g. "10 laptops at Rs. 500 each") or, if extraction is ever upgraded to
    send structured data directly, as a list of dicts. Returns (items, had_missing_price).
    """
    if isinstance(items_param, list):
        items = [{
            "description": i.get("description", "Item"),
            "quantity": float(i.get("quantity", 1)),
            "unit_price": float(i.get("unit_price", 0)),
        } for i in items_param]
    else:
        items = parse_items_text(str(items_param or ""))
    return items, has_missing_prices(items)


def _save_pdf(pdf_bytes: bytes, filename: str) -> str:
    path = os.path.join(PDF_OUTPUT_DIR, filename)
    with open(path, "wb") as f:
        f.write(pdf_bytes)
    return path


class CreateQuotationTool(BaseTool):
    @property
    def name(self) -> str:
        return "create_quotation"

    @property
    def description(self) -> str:
        return "Create a professional quotation/quote for a customer with items, quantities, prices, and optional discounts."

    @property
    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter("customer_name", "string", "Customer name"),
            ToolParameter("items", "string", "Items description with quantities and prices (e.g., '3 custom web modules at Rs. 45,000 each')"),
            ToolParameter("notes", "string", "Additional notes for the quotation", required=False),
            ToolParameter("discount_percent", "float", "Discount percentage", required=False, default=0),
            ToolParameter("tax_percent", "float", "Tax percentage (defaults to 16% GST)", required=False, default=DEFAULT_TAX_PERCENT),
            ToolParameter("valid_days", "integer", "Number of days the quotation is valid", required=False, default=30),
        ]

    @property
    def category(self) -> str:
        return "quotation"

    async def execute(self, params: dict) -> ToolResult:
        customer = params.get("customer_name")
        if not customer:
            return ToolResult(success=False, message="Customer name is required")

        items, missing_prices = _resolve_items(params.get("items", ""))
        if not items:
            return ToolResult(success=False, message="Could not find any items in the request. Please specify what's being quoted.")

        discount_percent = float(params.get("discount_percent") or 0)
        tax_percent = float(params.get("tax_percent") if params.get("tax_percent") is not None else DEFAULT_TAX_PERCENT)
        valid_days = int(params.get("valid_days") or 30)

        totals = calculate_totals(items, discount_percent, tax_percent)
        line_items = calculate_line_totals(items)

        with SessionLocal() as db:
            new_id = f"Q-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
            quotation = Quotation(
                id=new_id,
                client_name=customer,
                client_email=params.get("customer_email"),
                subtotal=totals["subtotal"],
                discount_percent=totals["discount_percent"],
                tax_percent=totals["tax_percent"],
                total_amount=totals["total_amount"],
                status="draft",
                valid_until=datetime.now(timezone.utc) + timedelta(days=valid_days),
                line_items=line_items,
                notes=params.get("notes"),
            )
            db.add(quotation)
            db.commit()
            db.refresh(quotation)

            pdf_bytes = generate_document_pdf(
                doc_type="QUOTATION",
                doc_number=quotation.id,
                date_str=quotation.created_at.strftime("%Y-%m-%d"),
                customer={"name": quotation.client_name, "company": None,
                          "email": quotation.client_email, "phone": None, "address": None},
                items=line_items,
                subtotal=totals["subtotal"], discount_percent=totals["discount_percent"],
                discount_amount=totals["discount_amount"], tax_percent=totals["tax_percent"],
                tax_amount=totals["tax_amount"], total=totals["total_amount"],
                extra_field_label="Valid Until",
                extra_field_value=quotation.valid_until.strftime("%Y-%m-%d"),
                status_label=quotation.status.upper(), notes=quotation.notes,
            )
            pdf_path = _save_pdf(pdf_bytes, f"{quotation.id}.pdf")

            message = f"📝 Quotation {quotation.id} created for {customer} — Total: Rs. {quotation.total_amount:,.2f}"
            if missing_prices:
                message += " ⚠️ Some items had no price specified and were set to Rs. 0 — please confirm before sending."

            return ToolResult(
                success=True,
                message=message,
                data={
                    "quotation_id": quotation.id,
                    "customer": quotation.client_name,
                    "items": line_items,
                    "subtotal": totals["subtotal"],
                    "discount_percent": totals["discount_percent"],
                    "tax_percent": totals["tax_percent"],
                    "total": quotation.total_amount,
                    "currency": "PKR",
                    "valid_until": quotation.valid_until.strftime("%Y-%m-%d"),
                    "status": quotation.status,
                    "pdf_path": pdf_path,
                    "had_missing_prices": missing_prices,
                },
                display_type="pdf",
            )


class CreateInvoiceTool(BaseTool):
    @property
    def name(self) -> str:
        return "create_invoice"

    @property
    def description(self) -> str:
        return "Create an invoice for a customer. Can be created from a quotation or from scratch."

    @property
    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter("customer_name", "string", "Customer name"),
            ToolParameter("items", "string", "Items description with quantities and prices", required=False),
            ToolParameter("due_days", "integer", "Payment due in N days", required=False, default=30),
            ToolParameter("discount_percent", "float", "Discount percentage", required=False, default=0),
            ToolParameter("tax_percent", "float", "Tax percentage (defaults to 16% GST)", required=False, default=DEFAULT_TAX_PERCENT),
            ToolParameter("quotation_id", "string", "Create invoice from existing quotation ID", required=False),
            ToolParameter(
                "payment_status", "string", "Initial payment status",
                required=False, default="unpaid", enum=["unpaid", "partial", "paid"],
            ),
        ]

    @property
    def category(self) -> str:
        return "invoice"

    async def execute(self, params: dict) -> ToolResult:
        customer = params.get("customer_name")
        if not customer:
            return ToolResult(success=False, message="Customer name is required")

        due_days = int(params.get("due_days") or 30)
        payment_status = params.get("payment_status") or "unpaid"

        with SessionLocal() as db:
            linked_quotation = None
            if params.get("quotation_id"):
                linked_quotation = db.query(Quotation).filter(Quotation.id == params["quotation_id"]).first()

            if params.get("items"):
                items, missing_prices = _resolve_items(params.get("items"))
                discount_percent = float(params.get("discount_percent") or 0)
                tax_percent = float(params.get("tax_percent") if params.get("tax_percent") is not None else DEFAULT_TAX_PERCENT)
            elif linked_quotation:
                items = linked_quotation.line_items
                discount_percent = linked_quotation.discount_percent
                tax_percent = linked_quotation.tax_percent
                missing_prices = False
            else:
                return ToolResult(success=False, message="Please specify items, or a valid quotation_id to convert.")

            if not items:
                return ToolResult(success=False, message="Could not find any items in the request.")

            totals = calculate_totals(items, discount_percent, tax_percent)
            line_items = calculate_line_totals(items)

            new_id = f"INV-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
            invoice = Invoice(
                id=new_id,
                client_name=customer,
                client_email=params.get("customer_email"),
                quotation_id=linked_quotation.id if linked_quotation else None,
                subtotal=totals["subtotal"],
                discount_percent=totals["discount_percent"],
                tax_percent=totals["tax_percent"],
                total_amount=totals["total_amount"],
                payment_status=payment_status,
                due_date=datetime.now(timezone.utc) + timedelta(days=due_days),
                line_items=line_items,
                notes=params.get("notes"),
            )
            db.add(invoice)
            db.commit()
            db.refresh(invoice)

            pdf_bytes = generate_document_pdf(
                doc_type="INVOICE",
                doc_number=invoice.id,
                date_str=invoice.created_at.strftime("%Y-%m-%d"),
                customer={"name": invoice.client_name, "company": None,
                          "email": invoice.client_email, "phone": None, "address": None},
                items=line_items,
                subtotal=totals["subtotal"], discount_percent=totals["discount_percent"],
                discount_amount=totals["discount_amount"], tax_percent=totals["tax_percent"],
                tax_amount=totals["tax_amount"], total=totals["total_amount"],
                extra_field_label="Due Date", extra_field_value=invoice.due_date.strftime("%Y-%m-%d"),
                status_label=invoice.payment_status.upper(),
            )
            pdf_path = _save_pdf(pdf_bytes, f"{invoice.id}.pdf")

            message = f"🧾 Invoice {invoice.id} created for {customer} — Total: Rs. {invoice.total_amount:,.2f} ({invoice.payment_status})"
            if missing_prices:
                message += " ⚠️ Some items had no price specified and were set to Rs. 0 — please confirm before sending."

            return ToolResult(
                success=True,
                message=message,
                data={
                    "invoice_id": invoice.id,
                    "customer": invoice.client_name,
                    "items": line_items,
                    "total": invoice.total_amount,
                    "currency": "PKR",
                    "due_date": invoice.due_date.strftime("%Y-%m-%d"),
                    "status": invoice.payment_status,
                    "pdf_path": pdf_path,
                    "had_missing_prices": missing_prices,
                },
                display_type="pdf",
            )
