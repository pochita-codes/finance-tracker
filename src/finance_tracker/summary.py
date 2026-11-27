"""
summary.py — compute functions for all views + Excel Summary write.
"""

import calendar
from collections import OrderedDict

from .workbook import (
    SHEET_TRANSACTIONS,
    SHEET_SUMMARY,
    load_budgets,
    load_expense_budgets,
    load_budget_categories,
    load_category_lookup,
    get_income_categories,
    get_spendable_income,
)

MONEY_FORMAT = "$#,##0.00"


def month_key(value):
    if hasattr(value, "year") and hasattr(value, "month"):
        return (value.year, value.month)
    if isinstance(value, str) and len(value) >= 7:
        try:
            return (int(value[0:4]), int(value[5:7]))
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------------------
# Core aggregation
# ---------------------------------------------------------------------------
def compute_month(wb, year, month):
    income_cats = get_income_categories(wb)
    budget_cats = load_budget_categories(wb)
    spent_by_sub = {}
    total_in = 0.0

    ws = wb[SHEET_TRANSACTIONS]
    for row in ws.iter_rows(min_row=2, values_only=True):
        date_v, category, sub, price = (row + (None,) * 4)[:4]
        if price is None or category is None:
            continue
        if month_key(date_v) != (year, month):
            continue
        price = float(price)
        category = str(category).strip()

        if category in income_cats:
            total_in += price
        elif category in budget_cats:
            sub_str = str(sub).strip() if sub else ""
            key = (category, sub_str)
            spent_by_sub[key] = spent_by_sub.get(key, 0.0) - price

    total_out = sum(spent_by_sub.values())
    return {
        "spent_by_sub": spent_by_sub,
        "total_in": total_in,
        "total_out": total_out,
    }


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
def compute_overview(wb, year, month):
    agg = compute_month(wb, year, month)
    spendable = get_spendable_income(wb)
    remaining = spendable - agg["total_out"]
    utilization = (agg["total_out"] / spendable * 100) if spendable > 0 else 0.0
    return {
        "year": year,
        "month": month,
        "spendable": spendable,
        "total_spent": agg["total_out"],
        "remaining": remaining,
        "utilization": utilization,
    }


# ---------------------------------------------------------------------------
# Expense patterns (daily, with optional category/sub filter)
# ---------------------------------------------------------------------------
def compute_daily_spending(wb, year, month,
                           filter_category=None, filter_sub=None):
    income_cats = get_income_categories(wb)
    daily = {}
    ws = wb[SHEET_TRANSACTIONS]
    for row in ws.iter_rows(min_row=2, values_only=True):
        date_v, category, sub, price = (row + (None,) * 4)[:4]
        if price is None or category is None:
            continue
        if month_key(date_v) != (year, month):
            continue
        price = float(price)
        category = str(category).strip()
        sub_str = str(sub).strip() if sub else ""

        if category in income_cats:
            continue
        if price >= 0:
            continue

        # Apply filters
        if filter_sub and sub_str.lower() != filter_sub.lower():
            continue
        if filter_category and not filter_sub and category.lower() != filter_category.lower():
            continue

        day = date_v.day if hasattr(date_v, "day") else int(str(date_v)[8:10])
        daily[day] = daily.get(day, 0.0) + (-price)

    num_days = calendar.monthrange(year, month)[1]
    return daily, num_days


# ---------------------------------------------------------------------------
# Detailed expense overview
# ---------------------------------------------------------------------------
def compute_detailed(wb, year, month, categories=None):
    """categories: optional list of category names to include (None = all)."""
    wanted = {c.lower() for c in categories} if categories else None
    agg = compute_month(wb, year, month)
    expense_budgets = load_expense_budgets(wb)

    groups = OrderedDict()
    for cat, sub, bud in expense_budgets:
        if wanted is not None and cat.lower() not in wanted:
            continue
        if cat not in groups:
            groups[cat] = []
        spent = round(agg["spent_by_sub"].get((cat, sub), 0.0), 2)
        remaining = round(bud - spent, 2)
        groups[cat].append((sub, bud, spent, remaining))

    return groups


# ---------------------------------------------------------------------------
# Transaction month range
# ---------------------------------------------------------------------------
def get_transaction_month_range(wb):
    ws = wb[SHEET_TRANSACTIONS]
    earliest = None
    latest = None
    for row in ws.iter_rows(min_row=2, values_only=True):
        date_v = row[0] if row else None
        ym = month_key(date_v)
        if ym is None:
            continue
        if earliest is None or ym < earliest:
            earliest = ym
        if latest is None or ym > latest:
            latest = ym
    return earliest, latest


# ---------------------------------------------------------------------------
# Excel Summary write (flat rows only)
# ---------------------------------------------------------------------------
def _clear_data_rows(ws):
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)


def _apply_money_format(ws, cols, min_row=2):
    for r in range(min_row, ws.max_row + 1):
        for c in cols:
            cell = ws.cell(row=r, column=c)
            if isinstance(cell.value, (int, float)):
                cell.number_format = MONEY_FORMAT


def recompute(wb, year, month):
    agg = compute_month(wb, year, month)
    expense_budgets = load_expense_budgets(wb)

    summ = wb[SHEET_SUMMARY]
    _clear_data_rows(summ)

    for cat, sub, bud in expense_budgets:
        spent = round(agg["spent_by_sub"].get((cat, sub), 0.0), 2)
        remaining = round(bud - spent, 2)
        summ.append([cat, sub, bud, spent, remaining])

    _apply_money_format(summ, cols=(3, 4, 5))
    return agg