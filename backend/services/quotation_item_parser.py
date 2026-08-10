
import re
from typing import List, Dict

# Split multiple items on " and " or on a comma FOLLOWED BY A SPACE and a digit
# (a new item's quantity). Deliberately requires whitespace after the comma so
# thousands separators like "150,000" (no space after the comma) are never split.
_SPLIT_PATTERN = re.compile(r"\s+and\s+|,\s+(?=\d)", re.IGNORECASE)

_ITEM_PATTERN = re.compile(
    r"^\s*(?P<qty>\d+(?:\.\d+)?)\s*(?:x\s+)?"          # quantity, optional "x"
    r"(?P<desc>[A-Za-z][\w\-\s]*?)"                     # description
    r"(?:\s+(?:at|for)\s+"                              # "at" / "for"
    r"(?:Rs\.?\s*|PKR\s*|\$\s*)?"                       # optional currency marker
    r"(?P<price>[\d,]+(?:\.\d+)?)"                      # price
    r"\s*(?:each|per\s*\w+|/\s*unit)?"                  # optional "each"/"per unit"
    r")?\s*$",
    re.IGNORECASE,
)


def parse_items_text(items_text: str) -> List[Dict]:
    """
    Returns a list of {"description", "quantity", "unit_price"} dicts.
    If a price can't be found for a segment, unit_price is 0 — the caller should
    surface that to the user rather than silently inventing a number.
    """
    if not items_text or not items_text.strip():
        return []

    segments = [s.strip() for s in _SPLIT_PATTERN.split(items_text) if s.strip()]
    parsed = []

    for segment in segments:
        match = _ITEM_PATTERN.match(segment)
        if match:
            qty = float(match.group("qty"))
            desc = match.group("desc").strip()
            price_str = match.group("price")
            price = float(price_str.replace(",", "")) if price_str else 0.0
            parsed.append({"description": desc, "quantity": qty, "unit_price": price})
        else:
            parsed.append({"description": segment, "quantity": 1, "unit_price": 0.0})

    return parsed


def has_missing_prices(items: List[Dict]) -> bool:
    return any(i["unit_price"] == 0 for i in items)
