"""
main.py — the terminal interface.

    python -m finance_tracker.main

Menu:  [a]dd  [i]mport  [s]ummary  [q]uit
Summary sub-menu:  [o]verview  [e]xpense patterns  [d]etailed
"""

import re
from datetime import datetime, timedelta
from pathlib import Path

from .workbook import (
    open_workbook, save_workbook, load_category_lookup,
    load_categories_table, load_expense_budgets,
    ensure_transaction_columns, load_existing_transactions,
    ensure_rules_sheet, load_merchant_rules, append_merchant_rule,
)
from .rules import DEFAULT_RULES, keyword_for, match_rule
from .importers.venmo import parse_venmo_csv, classify
from .transactions import resolve_subcategory, parse_price, add_transaction, is_income
from .summary import (
    recompute, compute_overview, compute_daily_spending, compute_detailed,
)
from .display import (
    console, show_categories_table, show_overview,
    show_expense_calendar, show_detailed,
    show_summary_menu, show_import_preview,
)


# ---------------------------------------------------------------------------
# Shared prompts
# ---------------------------------------------------------------------------
def _prompt_subcategory(lookup, categories_rows):
    while True:
        raw = input(
            "  What is the sub-category for this transaction? "
            "(type '?' to view sub-categories or leave blank to cancel): "
        ).strip()
        if raw == "":
            return None
        if raw == "?":
            show_categories_table(categories_rows)
            continue
        hit = resolve_subcategory(lookup, raw)
        if hit:
            return hit
        print(f"    '{raw}' isn't a known sub-category. Type '?' to see the list.")


def _prompt_price():
    while True:
        raw = input("  Price (+income / -expense, e.g. -45.20, blank to cancel): ").strip()
        if raw == "":
            return None
        try:
            return parse_price(raw)
        except ValueError:
            print("    Please enter a number, e.g. -45.20 for an expense or 3000 for income.")


def _prompt_date():
    """
    Ask for the transaction date. Blank = right now. Accepts YYYY-MM-DD,
    MM/DD/YYYY, or MM/DD (current year). A given date is stored at 12:00.
    """
    now = datetime.now().replace(second=0, microsecond=0)
    while True:
        raw = input("  Date (YYYY-MM-DD, blank = today): ").strip()
        if raw == "":
            return now
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d"):
            try:
                d = datetime.strptime(raw, fmt)
            except ValueError:
                continue
            if fmt == "%m/%d":
                try:
                    d = d.replace(year=now.year)
                except ValueError:       # Feb 29 in a non-leap year
                    continue
            return d.replace(hour=12, minute=0)
        print("    Couldn't read that. Use a form like 2026-11-15 or 11/15.")


def _prompt_month(label="Which month?", default_now=True):
    hint = "YYYY-MM, blank = current" if default_now else "YYYY-MM, blank to cancel"
    raw = input(f"  {label} [{hint}]: ").strip()
    if raw == "":
        if default_now:
            now = datetime.now()
            return (now.year, now.month)
        return None
    try:
        return (int(raw[0:4]), int(raw[5:7]))
    except (ValueError, IndexError):
        print("  Couldn't read that. Use the form 2026-07.")
        return None


def _prompt_categories(wb):
    """
    Ask which expense categories to show. Returns a list of canonical category
    names, or None for all categories. Returns [] if the user's input had no
    valid categories (caller should cancel).
    """
    valid = {}
    for cat, _, _ in load_expense_budgets(wb):
        valid.setdefault(cat.lower(), cat)

    while True:
        raw = input(
            "  Categories to show? (comma-separated, blank = all, '?' to list): "
        ).strip()
        if raw == "":
            return None
        if raw == "?":
            print("    " + ", ".join(valid.values()))
            continue
        picked, unknown = [], []
        for part in raw.split(","):
            name = part.strip().lower()
            if not name:
                continue
            if name in valid:
                if valid[name] not in picked:
                    picked.append(valid[name])
            else:
                unknown.append(part.strip())
        if unknown:
            print(f"    Unknown categor{'y' if len(unknown) == 1 else 'ies'}: "
                  f"{', '.join(unknown)}. Type '?' to see the list.")
            continue
        return picked


def _prompt_filter(wb):
    """
    Ask for an optional category and/or sub-category filter.
    Returns (filter_category, filter_sub, filter_label) — all None if no filter.
    """
    cat_raw = input("  Filter by category? (blank for all): ").strip()
    if cat_raw == "":
        return None, None, None

    # Validate category exists in expense budgets
    expense_budgets = load_expense_budgets(wb)
    valid_cats = {cat.lower(): cat for cat, _, _ in expense_budgets}
    if cat_raw.lower() not in valid_cats:
        print(f"    '{cat_raw}' isn't a known expense category.")
        return None, None, None
    canonical_cat = valid_cats[cat_raw.lower()]

    sub_raw = input("  Filter by sub-category? (blank for entire category): ").strip()
    if sub_raw == "":
        return canonical_cat, None, canonical_cat

    # Validate sub-category exists under that category
    valid_subs = {sub.lower(): sub for cat, sub, _ in expense_budgets
                  if cat.lower() == canonical_cat.lower()}
    if sub_raw.lower() not in valid_subs:
        print(f"    '{sub_raw}' isn't a known sub-category under {canonical_cat}.")
        return canonical_cat, None, canonical_cat
    canonical_sub = valid_subs[sub_raw.lower()]

    return canonical_cat, canonical_sub, f"{canonical_cat} > {canonical_sub}"


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
def _do_add():
    try:
        wb = open_workbook()
    except FileNotFoundError as e:
        print(f"  {e}\n")
        return
    lookup = load_category_lookup(wb)
    categories_rows = load_categories_table(wb)

    triple = _prompt_subcategory(lookup, categories_rows)
    if triple is None:
        print("  Cancelled.\n")
        return
    bucket, category, sub = triple

    price = _prompt_price()
    if price is None:
        print("  Cancelled.\n")
        return

    when = _prompt_date()
    notes = input("  Notes (optional): ").strip()

    kind = "income" if is_income(price) else "expense"
    print(f"\n  {when:%Y-%m-%d %H:%M}  {category} > {sub}  {price:+.2f} ({kind})")
    if input("  Save this? [Y/n]: ").strip().lower() not in ("", "y", "yes"):
        print("  Discarded.\n")
        return

    used = add_transaction(wb, category, sub, price, notes=notes, when=when)
    recompute(wb, used.year, used.month)
    save_workbook(wb)
    print(f"  Saved.\n")


def _clean_path(raw):
    """Accept a dragged-in path: strip quotes and shell backslash escapes."""
    raw = raw.strip()
    if len(raw) > 1 and raw[0] == raw[-1] and raw[0] in "'\"":
        raw = raw[1:-1]
    else:
        raw = re.sub(r"\\(.)", r"\1", raw)
    return Path(raw).expanduser()


def _money(amount):
    return f"{'-' if amount < 0 else '+'}${abs(amount):,.2f}"


def _categorize_venmo_row(row, kind, rules, lookup, categories_rows, new_rules):
    """
    Decide (category, sub, description, notes) for one Venmo row, prompting
    when the rule says 'always ask', the merchant is unknown, or the row is a
    payment to/from a person. Returns None if the user skips it.
    """
    if kind == "purchase":
        merchant = row.to or "(unknown merchant)"
        hit = match_rule(merchant, rules)
        if hit and hit[2]:
            triple = lookup.get(hit[2].lower())
            if triple:                       # known merchant -> automatic
                return triple[1], triple[2], merchant, merchant
        note_prompt = hit[3] if hit else ""
        print(f"\n  {row.when:%Y-%m-%d %H:%M}  {merchant}  {_money(row.amount)}")
    else:
        merchant = f"{row.type}: {row.from_} -> {row.to}"
        hit = None
        note_prompt = ""
        print(f"\n  {row.when:%Y-%m-%d %H:%M}  {row.type}  {_money(row.amount)}")
        print(f"    {row.from_} -> {row.to}   note: {row.note or '(none)'}")
        print("    Not a card purchase, so it's your call. Blank skips it.")

    triple = _prompt_subcategory(lookup, categories_rows)
    if triple is None:
        return None
    _bucket, category, sub = triple

    extra = input(f"  {note_prompt or 'Note (optional)'}: ").strip()
    base = merchant if kind == "purchase" else (row.note or merchant)
    notes = f"{base} - {extra}" if extra else base

    if kind == "purchase" and hit is None:
        kw = keyword_for(merchant)
        if kw and input(f"  Remember '{kw}' -> {sub} for future imports? [Y/n]: "
                        ).strip().lower() in ("", "y", "yes"):
            new_rules.append((kw, category, sub))
            rules.append((kw, category, sub, ""))
    return category, sub, merchant, notes


def _do_import():
    raw = input("  Venmo statement CSV (drag the file here, blank to cancel): ")
    if raw.strip() == "":
        print("  Cancelled.\n")
        return
    path = _clean_path(raw)
    try:
        rows = parse_venmo_csv(path)
    except (OSError, ValueError) as e:
        print(f"  {e}\n")
        return
    if not rows:
        print("  No transactions found in that file.\n")
        return

    try:
        wb = open_workbook()
    except FileNotFoundError as e:
        print(f"  {e}\n")
        return
    ensure_transaction_columns(wb)
    ensure_rules_sheet(wb, DEFAULT_RULES)
    lookup = load_category_lookup(wb)
    categories_rows = load_categories_table(wb)
    rules = load_merchant_rules(wb)
    existing = load_existing_transactions(wb)
    existing_ids = {e["external_id"] for e in existing if e["external_id"]}

    to_add, transfers, skipped, already, new_rules = [], [], [], [], []
    for row in sorted(rows, key=lambda r: r.when):
        if row.id in existing_ids:
            already.append(row)
            continue
        kind = classify(row)
        if kind == "transfer":
            transfers.append((row.when, row.type, row.amount))
            continue
        result = _categorize_venmo_row(row, kind, rules, lookup,
                                       categories_rows, new_rules)
        if result is None:
            skipped.append((row.when, row.to or row.type, row.amount))
            continue
        category, sub, merchant, notes = result
        to_add.append({
            "row": row, "when": row.when, "merchant": merchant,
            "category": category, "sub": sub, "amount": row.amount,
            "notes": notes,
        })

    warnings = []
    for r in to_add:
        for e in existing:
            w = e["when"]
            if (isinstance(w, datetime) and abs(e["price"] - r["amount"]) < 0.005
                    and abs(w - r["when"]) <= timedelta(days=1)):
                warnings.append(f"{r['when']:%Y-%m-%d %H:%M}  {r['merchant']}  "
                                f"{_money(r['amount'])}")
                break

    show_import_preview(to_add, transfers, skipped, already, warnings)
    if not to_add:
        return
    if input(f"  Import {len(to_add)} transaction(s)? [Y/n]: ").strip().lower() \
            not in ("", "y", "yes"):
        print("  Discarded. Nothing was saved.\n")
        return

    for r in to_add:
        add_transaction(wb, r["category"], r["sub"], r["amount"],
                        notes=r["notes"], when=r["when"],
                        source="venmo", external_id=r["row"].id)
    for kw, cat, sub in new_rules:
        append_merchant_rule(wb, kw, cat, sub)
    latest = max(r["when"] for r in to_add)
    recompute(wb, latest.year, latest.month)
    save_workbook(wb)
    print(f"  Imported {len(to_add)} transaction(s).\n")


def _do_summary():
    while True:
        show_summary_menu()
        try:
            choice = input("  > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if choice == "":
            break

        try:
            wb = open_workbook()
        except FileNotFoundError as e:
            print(f"  {e}\n")
            continue

        if choice in ("o", "overview"):
            ym = _prompt_month("Overview for which month?")
            if ym:
                data = compute_overview(wb, *ym)
                show_overview(data)

        elif choice in ("e", "expense"):
            ym = _prompt_month("Expense patterns for which month?")
            if ym:
                f_cat, f_sub, f_label = _prompt_filter(wb)
                daily, num_days = compute_daily_spending(
                    wb, *ym,
                    filter_category=f_cat, filter_sub=f_sub,
                )
                show_expense_calendar(*ym, daily, num_days,
                                      filter_label=f_label)

        elif choice in ("d", "detailed"):
            ym = _prompt_month("Detailed overview for which month?")
            if ym:
                cats = _prompt_categories(wb)
                groups = compute_detailed(wb, *ym, categories=cats)
                show_detailed(groups, *ym)

        else:
            print("  Please pick o, e, d, or leave blank to go back.")


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    try:
        wb = open_workbook()
    except FileNotFoundError as e:
        print(e)
        return
    lookup = load_category_lookup(wb)
    print(f"\nFinance tracker — {len(lookup)} sub-categories loaded.\n")
    del wb, lookup

    actions = {
        "a": _do_add, "add": _do_add,
        "i": _do_import, "import": _do_import,
        "s": _do_summary, "summary": _do_summary,
    }

    while True:
        try:
            choice = input("[a]dd  [i]mport  [s]ummary  [q]uit: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break
        if choice in ("q", "quit", "exit"):
            print("Bye. Chill on the money.")
            break
        action = actions.get(choice)
        if action:
            action()
        else:
            print("  Please pick a, i, s, or q.")


if __name__ == "__main__":
    main()