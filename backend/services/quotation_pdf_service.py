"""
PDF generation using ReportLab (pure Python — no system dependencies like
wkhtmltopdf/WeasyPrint need, which makes this easy to deploy anywhere).

generate_document_pdf() is shared by both quotations and invoices since their
layout is basically identical (header, customer info, items table, totals, footer).
"""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT
import io


COMPANY_NAME = "AI Employee OS"
COMPANY_TAGLINE = "Quotation & Invoice Module"


def generate_document_pdf(
    doc_type: str,          # "QUOTATION" or "INVOICE"
    doc_number: str,
    date_str: str,
    customer: dict,         # {"name":, "company":, "email":, "phone":, "address":}
    items: list,            # [{"description":, "quantity":, "unit_price":, "line_total":}]
    subtotal: float,
    discount_percent: float,
    discount_amount: float,
    tax_percent: float,
    tax_amount: float,
    total: float,
    extra_field_label: str = None,   # e.g. "Valid Until" or "Due Date"
    extra_field_value: str = None,
    status_label: str = None,        # e.g. "DRAFT" or "UNPAID"
    notes: str = None,
    currency_symbol: str = "Rs. ",    # this business uses PKR
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=20 * mm, bottomMargin=20 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleStyle", parent=styles["Heading1"], fontSize=20, spaceAfter=2)
    company_style = ParagraphStyle("Company", parent=styles["Normal"], fontSize=14, textColor=colors.HexColor("#1a1108"))
    tagline_style = ParagraphStyle("Tagline", parent=styles["Normal"], fontSize=9, textColor=colors.grey)
    right_style = ParagraphStyle("Right", parent=styles["Normal"], alignment=TA_RIGHT)
    status_style = ParagraphStyle("Status", parent=styles["Normal"], alignment=TA_RIGHT, fontSize=11,
                                   textColor=colors.HexColor("#c8954a"))

    elements = []

    # --- Header ---
    header_table = Table(
        [[
            Paragraph(f"<b>{COMPANY_NAME}</b><br/><font size=9 color='grey'>{COMPANY_TAGLINE}</font>", styles["Normal"]),
            Paragraph(f"<b>{doc_type} #{doc_number}</b><br/>Date: {date_str}" +
                      (f"<br/>Status: {status_label}" if status_label else ""), right_style),
        ]],
        colWidths=[100 * mm, 70 * mm],
    )
    header_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elements.append(header_table)
    elements.append(Spacer(1, 10 * mm))

    # --- Bill To ---
    customer_lines = [f"<b>Bill To:</b>", customer.get("name", "")]
    if customer.get("company"):
        customer_lines.append(customer["company"])
    if customer.get("email"):
        customer_lines.append(customer["email"])
    if customer.get("phone"):
        customer_lines.append(customer["phone"])
    if customer.get("address"):
        customer_lines.append(customer["address"])
    elements.append(Paragraph("<br/>".join(customer_lines), styles["Normal"]))

    if extra_field_label and extra_field_value:
        elements.append(Spacer(1, 3 * mm))
        elements.append(Paragraph(f"<b>{extra_field_label}:</b> {extra_field_value}", styles["Normal"]))

    elements.append(Spacer(1, 8 * mm))

    # --- Items table ---
    table_data = [["Description", "Qty", "Unit Price", "Line Total"]]
    for item in items:
        table_data.append([
            item["description"],
            str(item["quantity"]),
            f"{currency_symbol}{item['unit_price']:,.2f}",
            f"{currency_symbol}{item['line_total']:,.2f}",
        ])

    items_table = Table(table_data, colWidths=[80 * mm, 25 * mm, 32.5 * mm, 32.5 * mm])
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1108")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f0e8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 6 * mm))

    # --- Totals ---
    totals_data = [["Subtotal", f"{currency_symbol}{subtotal:,.2f}"]]
    if discount_percent:
        totals_data.append([f"Discount ({discount_percent}%)", f"-{currency_symbol}{discount_amount:,.2f}"])
    if tax_percent:
        totals_data.append([f"Tax ({tax_percent}%)", f"{currency_symbol}{tax_amount:,.2f}"])
    totals_data.append(["TOTAL", f"{currency_symbol}{total:,.2f}"])

    totals_table = Table(totals_data, colWidths=[125 * mm, 45 * mm])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, -1), (-1, -1), 12),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#1a1108")),
        ("TOPPADDING", (0, -1), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (0, -1), 12),
    ]))
    elements.append(totals_table)

    if notes:
        elements.append(Spacer(1, 10 * mm))
        elements.append(Paragraph(f"<b>Notes:</b> {notes}", styles["Normal"]))

    elements.append(Spacer(1, 15 * mm))
    elements.append(Paragraph(
        "Generated by AI Employee OS — Quotation & Invoice Module", tagline_style
    ))

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()
