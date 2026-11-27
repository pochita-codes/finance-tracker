"""
workbook.py — everything that touches the Excel file directly.
"""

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