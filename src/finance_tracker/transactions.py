"""
transactions.py — validate and append a single transaction row.

Convention: Price is POSITIVE for income, NEGATIVE for an expense.
"""

from datetime import datetime
from .workbook import SHEET_TRANSACTIONS, ensure_transaction_columns

DATE_DISPLAY_FORMAT = "yyyy-mm-dd hh:mm"


def resolve_subcategory(lookup, raw):
    if raw is None:
        return None
    return lookup.get(raw.strip().lower())


def parse_price(raw):
    cleaned = str(raw).strip().replace(",", "")
    if cleaned == "":
        raise ValueError("empty price")
    return float(cleaned)


def add_transaction(wb, category, sub, price, notes="", when=None,
                    source="manual", external_id=""):
    if when is None:
        when = datetime.now().replace(second=0, microsecond=0)
    ensure_transaction_columns(wb)
    ws = wb[SHEET_TRANSACTIONS]
    ws.append([when, category, sub, price, notes or "", source, external_id])
    ws.cell(row=ws.max_row, column=1).number_format = DATE_DISPLAY_FORMAT
    return when


def is_income(price):
    return price >= 0