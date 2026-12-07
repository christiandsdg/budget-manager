# Personal Budget Manager

A command-line budget manager in Python. It records income and expenses in a CSV file and, since Release 2, analyzes that file with pandas: it checks the data, lists invalid rows, and shows summaries per currency.

## Setup

You need [uv](https://docs.astral.sh/uv/). Then:

```bash
git clone https://github.com/christiandsdg/budget-manager.git
cd budget-manager
uv sync
```

`uv sync` installs Python 3.14, pandas and pytest into the project. Run every command below from the project folder.

## Commands

### Analyze a file

```bash
uv run budget-manager --file data/sample_transactions.csv analyze
```

```
Overview (per currency)
currency  transactions   income  expenses  balance
     EUR            24 7,350.00  3,935.35 3,414.65
     USD             2   300.00     45.00   255.00
     XCG             1   500.00      0.00   500.00

Monthly summary
currency   month  transactions   income  expenses  balance
     EUR 2026-01             7 2,400.00  1,238.90 1,161.10
     EUR 2026-02             8 2,400.00  1,329.50 1,070.50
     EUR 2026-03             9 2,550.00  1,366.95 1,183.05
     USD 2026-01             1   300.00      0.00   300.00
     USD 2026-02             1     0.00     45.00   -45.00
     XCG 2026-03             1   500.00      0.00   500.00

Expense ranking (share = % of that currency's total expenses)
currency      category  expenses  share_pct
     EUR       housing  2,850.00      72.42
     EUR          food    346.70       8.81
     EUR     utilities    264.35       6.72
     EUR        health    165.00       4.19
     EUR     transport    163.80       4.16
     EUR entertainment    145.50       3.70
     USD         other     45.00     100.00
XCG: category share N/A (no expenses)
```

- Currencies are never added together. Every total is per currency.
- **Category share** = category expenses ÷ total expenses in that currency × 100. If a currency has no expenses, the share is N/A.

A file with problems still works. Invalid rows are listed with the reason, and only valid rows are analyzed:

```bash
uv run budget-manager --file data/sample_invalid.csv analyze
```

```
Skipped 12 invalid row(s)
 row   id                                                                                                            reason
   4 T003                                                                             duplicate id 'T003' (appears 2 times)
   5 T003                                                                             duplicate id 'T003' (appears 2 times)
   6 T004                                                                     date '2026-02-30' is not a real calendar date
...
```

### Filter transactions

By year-month, by category, or both:

```bash
uv run budget-manager --file data/sample_transactions.csv filter --month 2026-03 --category food
```

```
2 matching transaction(s)
  id       date    kind category  amount currency
T019 2026-03-04 expense     food   58.35      EUR
T023 2026-03-19 expense     food   66.10      EUR

Totals for this selection
currency  transactions  income  expenses  balance
     EUR             2    0.00    124.45  -124.45
```

### Export the reports

```bash
uv run budget-manager --file data/sample_transactions.csv export --out-dir reports
```

This writes `monthly_summary.csv`, `expense_ranking.csv` and `invalid_rows.csv` to `reports/`. It never overwrites the input file. The files in [`reports/`](reports) were made with this command.

### Practice 1 commands

```bash
uv run budget-manager add --date 2026-03-15 --kind expense --category food --amount 18.50 --currency EUR
uv run budget-manager list
uv run budget-manager report
uv run budget-manager          # interactive menu
```

Without `--file`, the program uses `data/transactions.csv`.

## Data rules

| Field    | Rule |
|----------|------|
| id       | `T` and at least three digits, e.g. `T001` |
| date     | `YYYY-MM-DD`, a real date |
| kind     | `expense` or `income` |
| category | `entertainment`, `food`, `health`, `housing`, `other`, `salary`, `transport` or `utilities` |
| amount   | greater than 0, at most 2 decimals, `.` as the decimal separator |
| currency | a valid ISO 4217 code, e.g. `EUR` |

- **Duplicate ids:** if two rows share an id, **both** are excluded, because there's no way to know which one is right.
- **Missing file, empty file or missing columns:** the analysis stops with a clear error message.
- The analysis only reads the file. It never changes it.

## Tests

```bash
uv run pytest
```

## Known limitations

- No currency conversion, so there's no total across currencies.
- Only amounts with up to 2 decimals.
- Categories aren't tied to kinds, so an expense in `salary` is accepted.
- Excluding all copies of a duplicate id also removes the correct copy until the file is fixed.
- The sample data is small and made up.

## Interpretation

I have two findings which originate from the analyze output above. The first finding is that a significant majority of EUR spending consists of housing costs, at 72.42%. The next greatest category is food at only 8.81%. My second finding is that expenses slowly rose month-over-month. Expenses rose 10.3% from January to March. A limitation of the dataset is its size, at only 27 transactions. This is not enough for the observed trends to be statistically significant. 

## Submitted version

Please assess commit `8c8202b`.