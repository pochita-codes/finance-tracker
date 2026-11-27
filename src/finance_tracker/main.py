"""
main.py — the terminal interface.

    python -m finance_tracker.main

Menu:  [a]dd  [s]ummary  [q]uit
Summary sub-menu:  [o]verview  [s]avings  [e]xpense patterns  [d]etailed
"""

from datetime import datetime

from .workbook import (
    open_workbook, save_workbook, load_category_lookup,
    load_categories_table, load_expense_budgets,
)
from .transactions import resolve_subcategory, parse_price, add_transaction, is_income
from .summary import (
    recompute, compute_overview, compute_savings_range,
    compute_daily_spending, compute_detailed, get_transaction_month_range,
)
from .display import (
    console, show_categories_table, show_overview,
    show_savings_chart, show_expense_calendar, show_detailed,
    show_summary_menu,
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


def _prompt_month_range(wb):
    earliest, latest = get_transaction_month_range(wb)
    if earliest is None:
        print("  No transactions found.\n")
        return None

    e_label = f"{earliest[0]}-{earliest[1]:02d}"
    l_label = f"{latest[0]}-{latest[1]:02d}"
    print(f"  Data available from {e_label} to {l_label}.")

    start_raw = input(f"  Start month [YYYY-MM, blank = {e_label}]: ").strip()
    if start_raw == "":
        start = earliest
    else:
        try:
            start = (int(start_raw[0:4]), int(start_raw[5:7]))
        except (ValueError, IndexError):
            print("  Couldn't read that. Use the form 2026-07.")
            return None

    end_raw = input(f"  End month [YYYY-MM, blank = {l_label}]: ").strip()
    if end_raw == "":
        end = latest
    else:
        try:
            end = (int(end_raw[0:4]), int(end_raw[5:7]))
        except (ValueError, IndexError):
            print("  Couldn't read that. Use the form 2026-07.")
            return None

    if start > end:
        print("  Start must be before or equal to end.")
        return None

    return start, end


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

    notes = input("  Notes (optional): ").strip()

    kind = "income" if is_income(price) else "expense"
    when = datetime.now().replace(second=0, microsecond=0)
    print(f"\n  {when:%Y-%m-%d %H:%M}  {category} > {sub}  {price:+.2f} ({kind})")
    if input("  Save this? [Y/n]: ").strip().lower() not in ("", "y", "yes"):
        print("  Discarded.\n")
        return

    used = add_transaction(wb, category, sub, price, notes=notes, when=when)
    recompute(wb, used.year, used.month)
    save_workbook(wb)
    print(f"  Saved.\n")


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

        elif choice in ("s", "savings"):
            result = _prompt_month_range(wb)
            if result:
                start, end = result
                f_cat, f_sub, f_label = _prompt_filter(wb)
                savings = compute_savings_range(
                    wb, start, end,
                    filter_category=f_cat, filter_sub=f_sub,
                )
                show_savings_chart(savings, filter_label=f_label)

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
                groups = compute_detailed(wb, *ym)
                show_detailed(groups, *ym)

        else:
            print("  Please pick o, s, e, d, or leave blank to go back.")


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
        "s": _do_summary, "summary": _do_summary,
    }

    while True:
        try:
            choice = input("[a]dd  [s]ummary  [q]uit: ").strip().lower()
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
            print("  Please pick a, s, or q.")


if __name__ == "__main__":
    main()