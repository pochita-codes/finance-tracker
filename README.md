# finance-tracker
A terminal based personal spending and budget tracker. Allows user to budget their money, add in transactions and view monthly summaries of their spending through different views.

The tool tracks spending against a monthly **disposable income** (the `income` budgets in the workbook, currently $3,000). Income itself is not recorded as transactions.

An Excel workbook (`data/budget_final.xlsx`) is the single source of truth and can be opened in Excel at any time. The Python code only reads from and writes to that file. Every save first copies the old workbook into `backups/`.

---

## Setup

```bash
conda create -n finance-tracker python=3.13
conda activate finance-tracker
cd path/to/finance-tracker
pip install -e .
```

Run it:

```bash
conda activate finance-tracker
python -m finance_tracker.main
```

Close the workbook in Excel before adding or importing transactions, otherwise saving can fail.

---

## Menu

```
[a]dd  [i]mport  [s]ummary  [q]uit
```

### `a` — Add a transaction by hand
Prompts for sub-category (`?` lists them), price, **date** (blank = today; accepts `2026-11-03`, `11/03/2026` or `11/15`), and optional notes, then asks you to confirm. Use this for anything that doesn't come from a statement, such as PNC card purchases.

Sign convention: **negative = expense, positive = income / refund.** A positive amount in an expense category reduces that category's spending.

### `i` — Import a Venmo statement
Drag a Venmo statement CSV into the terminal (or paste its path). Put statements in `statements/`, which is git-ignored.

- **Card and merchant purchases** are recorded as expenses. Pending vs. complete is ignored.
- **Transfers** (Instant Add Funds, bank transfers, cash-outs) are skipped. They are not income or spending.
- **Payments to/from people** are skipped by default and the tool asks you about each one so you can categorize it.
- **Times** are converted from UTC to US Central.
- **Categories** come from the `MerchantRules` sheet. Known merchants are categorized automatically; Amazon, Shell and bars always prompt you (with a note prompt); unknown merchants prompt once and can be remembered. Only existing categories are ever used.
- **Duplicates:** each Venmo transaction ID is stored in the `ExternalID` column, so re-importing an overlapping statement never double-counts. The preview also warns about manual entries with the same amount within a day.
- You see a preview and confirm before anything is written.

### `s` — Summary views
- **Overview** — for a month: disposable income, total spent, remaining, budget utilization.
- **Expense patterns** — calendar of daily spending with daily/weekly averages. Optional category or sub-category filter.
- **Detailed** — per-category tables of each sub-category's budget vs. spent, color-coded. Show all categories, one, or several (comma-separated).

---

## The money model

Three levels, defined in the `Categories` sheet: **Bucket** (`fundamental`, `fun`, `income`) → **Category** (`housing`, `groceries`, ...) → **Sub-category** (`rent`, `eating out`, ...). You only pick the sub-category when adding a transaction; the category is stored with it.

---

## Workbook structure (`data/budget_final.xlsx`)

| Sheet | Columns | Maintained by | Purpose |
|---|---|---|---|
| `Categories` | Bucket, Category, Sub-category | You (in Excel) | Master hierarchy and list of valid sub-categories. |
| `Budgets` | Category, Sub-category, Budget | You (in Excel) | Monthly budget per sub-category. `income` rows define disposable income. |
| `Transactions` | Date, Category, Sub-category, Price, Notes, Source, ExternalID | The tool (appended) | One row per transaction. `Source` is `manual` or `venmo`; `ExternalID` is the Venmo ID. |
| `Summary` | Category, Sub-category, Budget, Spent, Remaining | The tool (rewritten) | Budget vs. spend for the most recently added/imported month. Don't hand-edit. |
| `MerchantRules` | Keyword, Category, Sub-category, Note prompt | You / the tool | Merchant keyword → category. Blank category means "always ask". |

The in-tool views calculate from `Transactions` directly; the `Summary` sheet is a convenience copy for Excel.

---

## Project layout

```
src/finance_tracker/
├── main.py          terminal UI, menus and prompts
├── workbook.py      all direct Excel access (open/save/backup, loaders)
├── transactions.py  validate and append one transaction
├── summary.py       compute the views + write the Summary sheet
├── display.py       rich-based terminal rendering
├── rules.py         merchant keyword → category matching
└── importers/
    └── venmo.py     parse a Venmo CSV (no prompting, no Excel)
data/                workbook (git-ignored)
backups/             timestamped workbook copies (git-ignored)
statements/          bank/Venmo statements (git-ignored)
```

`data/`, `backups/` and `statements/` are git-ignored because they contain personal financial information.
