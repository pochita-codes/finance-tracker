"""
workbook.py — everything that touches the Excel file directly.
"""

from copy import copy
from datetime import datetime
from pathlib import Path
import shutil

from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
BACKUP_DIR = PROJECT_ROOT / "backups"
WORKBOOK_PATH = DATA_DIR / "budget_final.xlsx"

SHEET_CATEGORIES = "Categories"
SHEET_BUDGETS = "Budgets"
SHEET_TRANSACTIONS = "Transactions"
SHEET_SUMMARY = "Summary"
SHEET_RULES = "MerchantRules"

# Transactions columns beyond the original five (Date..Notes).
TRANSACTION_EXTRA_HEADERS = {6: "Source", 7: "ExternalID"}
RULES_HEADER = ["Keyword", "Category", "Sub-category", "Note prompt"]


def open_workbook(path=WORKBOOK_PATH):
    if not path.exists():
        raise FileNotFoundError(
            f"Couldn't find the workbook at:\n  {path}\n"
            f"Make sure your Excel file is named 'budget_final.xlsx' and lives "
            f"in the 'data' folder."
        )
    return load_workbook(path)


def save_workbook(wb, path=WORKBOOK_PATH, backup=True):
    if backup and path.exists():
        BACKUP_DIR.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, BACKUP_DIR / f"{path.stem}-{stamp}{path.suffix}")
    wb.save(path)


def load_category_lookup(wb):
    """sub-category (lowercased) -> (bucket, category, canonical sub-category)."""
    ws = wb[SHEET_CATEGORIES]
    lookup = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        bucket, category, sub = (row + (None, None, None))[:3]
        if not sub:
            continue
        lookup[str(sub).strip().lower()] = (
            str(bucket).strip(),
            str(category).strip(),
            str(sub).strip(),
        )
    return lookup


def load_categories_table(wb):
    """Return the full Categories table as a list of (bucket, category, sub) for display."""
    ws = wb[SHEET_CATEGORIES]
    rows = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        bucket, category, sub = (row + (None, None, None))[:3]
        if sub:
            rows.append((str(bucket).strip(), str(category).strip(), str(sub).strip()))
    return rows


def load_budgets(wb):
    """Return ordered list of (category, sub_category, monthly_budget)."""
    ws = wb[SHEET_BUDGETS]
    out = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        category, sub, amount = (row + (None, None, None))[:3]
        if not category or not sub:
            continue
        out.append((
            str(category).strip(),
            str(sub).strip(),
            float(amount) if amount is not None else 0.0,
        ))
    return out


def load_budget_categories(wb):
    """Return the set of category names that have at least one budget row."""
    return {cat for cat, _, _ in load_budgets(wb)}


def get_income_categories(wb):
    """Return the set of category names whose bucket is 'income'."""
    ws = wb[SHEET_CATEGORIES]
    income_cats = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        bucket, category, sub = (row + (None, None, None))[:3]
        if bucket and str(bucket).strip().lower() == "income" and category:
            income_cats.add(str(category).strip())
    return income_cats


def load_expense_budgets(wb):
    """Return only expense budgets (exclude income sub-categories)."""
    income_cats = get_income_categories(wb)
    return [(cat, sub, amt) for cat, sub, amt in load_budgets(wb)
            if cat not in income_cats]


def load_income_budgets(wb):
    """Return only income budgets (spendable income)."""
    income_cats = get_income_categories(wb)
    return [(cat, sub, amt) for cat, sub, amt in load_budgets(wb)
            if cat in income_cats]


def get_spendable_income(wb):
    """Sum of income sub-category budgets = spendable income."""
    return sum(amt for _, _, amt in load_income_budgets(wb))


# ---------------------------------------------------------------------------
# Import support: Source / ExternalID columns and merchant rules
# ---------------------------------------------------------------------------
def ensure_transaction_columns(wb):
    """Add 'Source' and 'ExternalID' headers to Transactions if missing.
    Rows without a Source are treated as manual entries."""
    ws = wb[SHEET_TRANSACTIONS]
    for col, name in TRANSACTION_EXTRA_HEADERS.items():
        cell = ws.cell(row=1, column=col)
        if cell.value is None:
            cell.value = name
            cell._style = copy(ws.cell(row=1, column=5)._style)


def load_existing_transactions(wb):
    """Return [{'when', 'price', 'external_id'}] for every Transactions row."""
    ws = wb[SHEET_TRANSACTIONS]
    out = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        when, _cat, _sub, price, _notes, _src, ext = (row + (None,) * 7)[:7]
        if price is None:
            continue
        out.append({
            "when": when,
            "price": float(price),
            "external_id": str(ext).strip() if ext else "",
        })
    return out


def ensure_rules_sheet(wb, seed_rows):
    """Return the MerchantRules sheet, creating it (with seed rules) if absent."""
    if SHEET_RULES in wb.sheetnames:
        return wb[SHEET_RULES]
    ws = wb.create_sheet(SHEET_RULES)
    ws.append(RULES_HEADER)
    for row in seed_rows:
        ws.append(list(row))
    for letter, width in zip("ABCD", (24, 16, 18, 34)):
        ws.column_dimensions[letter].width = width
    return ws


def load_merchant_rules(wb):
    """Return [(keyword, category, sub_category, note_prompt)], lowercased keyword.
    A blank sub-category means 'always ask me'."""
    ws = wb[SHEET_RULES]
    rules = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        kw, cat, sub, prompt = (row + (None,) * 4)[:4]
        if not kw or not str(kw).strip():
            continue
        rules.append((
            str(kw).strip().lower(),
            str(cat).strip() if cat else "",
            str(sub).strip() if sub else "",
            str(prompt).strip() if prompt else "",
        ))
    return rules


def append_merchant_rule(wb, keyword, category, sub):
    wb[SHEET_RULES].append([keyword, category, sub, ""])
