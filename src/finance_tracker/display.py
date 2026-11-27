"""
display.py — all terminal rendering using rich.
"""

import calendar

from rich.console import Console
from rich.table import Table
from rich.text import Text

console = Console()


# ---------------------------------------------------------------------------
# Categories table (for '?')
# ---------------------------------------------------------------------------
def show_categories_table(categories_rows):
    table = Table(title="Sub-categories", show_lines=False, pad_edge=True,
                  title_style="")
    table.add_column("Bucket", style="dim")
    table.add_column("Category", style="dim")
    table.add_column("Sub-category", style="white bold")

    prev_bucket = None
    prev_cat = None
    for bucket, cat, sub in categories_rows:
        b_display = bucket if bucket != prev_bucket else ""
        c_display = cat if cat != prev_cat or bucket != prev_bucket else ""
        table.add_row(b_display, c_display, sub)
        prev_bucket = bucket
        prev_cat = cat

    console.print()
    console.print(table)
    console.print()


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
def show_overview(data):
    month_name = calendar.month_name[data["month"]]
    table = Table(
        title=f"{month_name} {data['year']} Overview",
        title_style="",
        show_header=False,
        padding=(0, 2),
        min_width=40,
    )
    table.add_column("Label", style="bold")
    table.add_column("Value", justify="right")

    table.add_row("Spendable Income", f"${data['spendable']:,.2f}")
    table.add_row("Total Spent", f"${data['total_spent']:,.2f}")

    rem = data["remaining"]
    rem_style = "green" if rem >= 0 else "red bold"
    table.add_row("Remaining", Text(f"${rem:,.2f}", style=rem_style))

    util = data["utilization"]
    util_style = "green" if util <= 100 else "red bold"
    table.add_row("Budget Utilization", Text(f"{util:.1f}%", style=util_style))

    console.print()
    console.print(table)
    console.print()


# ---------------------------------------------------------------------------
# Expense patterns (calendar)
# ---------------------------------------------------------------------------
def show_expense_calendar(year, month, daily_spending, num_days,
                          filter_label=None):
    month_name = calendar.month_name[month]
    title = f"{month_name} {year}"
    if filter_label:
        title += f" — {filter_label}"

    console.print()
    console.print(title)
    console.print()

    table = Table(show_header=True, show_lines=True, pad_edge=True, min_width=70)
    for day_name in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
        table.add_column(day_name, justify="center", min_width=8)

    cal = calendar.monthcalendar(year, month)
    for week in cal:
        row_cells = []
        for day in week:
            if day == 0:
                row_cells.append("")
            else:
                spent = daily_spending.get(day, 0)
                if spent > 0:
                    row_cells.append(
                        f"[bold]{day}[/bold]\n[green]${spent:,.0f}[/green]"
                    )
                else:
                    row_cells.append(f"[dim]{day}[/dim]")
        table.add_row(*row_cells)

    console.print(table)

    days_with_spending = len(daily_spending)
    total_spent = sum(daily_spending.values())
    daily_avg = total_spent / num_days if num_days > 0 else 0
    weeks = num_days / 7
    weekly_avg = total_spent / weeks if weeks > 0 else 0

    console.print()
    stats = Table(show_header=False, padding=(0, 2), min_width=40)
    stats.add_column("Label", style="bold")
    stats.add_column("Value", justify="right")
    stats.add_row("Days with spending", f"{days_with_spending} / {num_days}")
    stats.add_row("Daily average", f"${daily_avg:,.2f}")
    stats.add_row("Weekly average", f"${weekly_avg:,.2f}")
    console.print(stats)
    console.print()


# ---------------------------------------------------------------------------
# Detailed expense overview
# ---------------------------------------------------------------------------
def show_detailed(groups, year, month):
    month_name = calendar.month_name[month]
    console.print()
    console.print(f"Detailed Expense Overview — {month_name} {year}")
    if not groups:
        console.print("  No matching categories.")
    console.print()

    for category, subs in groups.items():
        table = Table(title=category, title_style="", min_width=55,
                      pad_edge=True)
        table.add_column("Sub-category", style="white")
        table.add_column("Budget", justify="right")
        table.add_column("Spent", justify="right")
        table.add_column("Remaining", justify="right")

        cat_budget = 0.0
        cat_spent = 0.0
        for sub, bud, spent, remaining in subs:
            if remaining < 0:
                style = "red"
            elif spent > 0:
                style = "green"
            else:
                style = "dim"
            table.add_row(
                sub,
                f"${bud:,.2f}",
                Text(f"${spent:,.2f}", style=style),
                Text(f"${remaining:,.2f}", style=style),
            )
            cat_budget += bud
            cat_spent += spent

        cat_rem = cat_budget - cat_spent
        total_style = "red bold" if cat_rem < 0 else "green bold"
        table.add_row(
            "TOTAL",
            f"${cat_budget:,.2f}",
            Text(f"${cat_spent:,.2f}", style=total_style),
            Text(f"${cat_rem:,.2f}", style=total_style),
            end_section=True,
        )
        console.print(table)
        console.print()


# ---------------------------------------------------------------------------
# Import preview
# ---------------------------------------------------------------------------
def show_import_preview(to_add, transfers, skipped, already, warnings):
    """to_add: dicts with when/merchant/category/sub/amount.
    transfers: [(when, type, amount)]. skipped: [(when, label, amount)]."""
    console.print()
    if to_add:
        table = Table(title="Ready to import", title_style="", pad_edge=True)
        table.add_column("Date")
        table.add_column("Description")
        table.add_column("Category > Sub-category")
        table.add_column("Amount", justify="right")
        for r in to_add:
            amt = r["amount"]
            style = "red" if amt < 0 else "green"
            sign = "-" if amt < 0 else "+"
            table.add_row(
                f"{r['when']:%Y-%m-%d %H:%M}",
                r["merchant"],
                f"{r['category']} > {r['sub']}",
                Text(f"{sign}${abs(amt):,.2f}", style=style),
            )
        console.print(table)
        net = sum(r["amount"] for r in to_add)
        console.print(f"  Net: {'-' if net < 0 else '+'}${abs(net):,.2f} across {len(to_add)} transaction(s)")
    else:
        console.print("  Nothing new to import.")

    console.print()
    console.print(f"  Already imported (skipped): {len(already)}")
    console.print(f"  Transfers (not income or spending, skipped): {len(transfers)}")
    for when, typ, amt in transfers:
        console.print(f"    [dim]{when:%Y-%m-%d %H:%M}  {typ}  {"-" if amt < 0 else "+"}${abs(amt):,.2f}[/dim]")
    console.print(f"  Skipped by you: {len(skipped)}")
    for when, label, amt in skipped:
        console.print(f"    [dim]{when:%Y-%m-%d %H:%M}  {label}  {"-" if amt < 0 else "+"}${abs(amt):,.2f}[/dim]")
    if warnings:
        console.print()
        console.print("  [yellow]Possible duplicates of existing entries "
                      "(same amount within a day) — still imported:[/yellow]")
        for w in warnings:
            console.print(f"    [yellow]{w}[/yellow]")
    console.print()


# ---------------------------------------------------------------------------
# Summary sub-menu display
# ---------------------------------------------------------------------------
def show_summary_menu():
    console.print()
    console.print("What would you like to see? (Refer to the descriptions below for each view.)")
    console.print()
    console.print(r"  \[o]verview  \[e]xpense patterns  \[d]etailed  (blank to go back)")
    console.print()
    console.print("  [dim]o — Overview:[/dim]          Big-picture snapshot for a month: spendable income, total spent, remaining, and budget utilization.")
    console.print("  [dim]e — Expense patterns:[/dim]  Calendar view of daily spending for a month with daily and weekly averages. Filterable by category or sub-category.")
    console.print("  [dim]d — Detailed:[/dim]          Per-category tables of each sub-category's budget vs. spent, color-coded over/under. Show all categories or pick one or more.")
    console.print()