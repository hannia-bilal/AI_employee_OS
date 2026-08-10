"""
Quotation & Invoice Calculation Service
----------------------------------------
Pure functions, no DB — takes/returns plain dicts so they're easy to test and
reuse for both Quotation.line_items and Invoice.line_items (both are JSON columns
storing [{"description", "quantity", "unit_price"}, ...]).
"""
from typing import List, Dict


def calculate_line_totals(items: List[Dict]) -> List[Dict]:
    """Adds a computed line_total to each item."""
    result = []
    for item in items:
        qty = float(item.get("quantity", 1))
        price = float(item.get("unit_price", 0))
        result.append({
            "description": str(item.get("description", "Item")),
            "quantity": qty,
            "unit_price": price,
            "line_total": round(qty * price, 2),
        })
    return result


def calculate_totals(items: List[Dict], discount_percent: float = 0, tax_percent: float = 0) -> Dict:
    """
    subtotal        = sum(quantity * unit_price)
    discount_amount = subtotal * (discount_percent / 100)
    tax_amount      = (subtotal - discount_amount) * (tax_percent / 100)
    total_amount    = subtotal - discount_amount + tax_amount
    """
    subtotal = round(sum(float(i.get("quantity", 1)) * float(i.get("unit_price", 0)) for i in items), 2)
    discount_amount = round(subtotal * (discount_percent / 100), 2)
    taxable = subtotal - discount_amount
    tax_amount = round(taxable * (tax_percent / 100), 2)
    total_amount = round(taxable + tax_amount, 2)

    return {
        "subtotal": subtotal,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "tax_percent": tax_percent,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }
