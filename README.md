# Personal Budget Manager

A command-line budget manager written in Python. You record income and expenses, list them in date order, and get a report with income, expenses, balance and a per-category breakdown. Each currency is reported separately. All data is kept in a plain CSV file you can open in any spreadsheet program.

## Requirements

- Python 3.14 or newer
- [uv](https://docs.astral.sh/uv/) (manages the Python version, virtual environment and dependencies)

Install uv if you don't have it:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## Setup

```bash
git clone https://github.com/christiandsdg/budget-manager.git
cd budget-manager
uv sync
```

`uv sync` creates a `.venv` folder in the project, installs Python 3.14 there if needed, and installs the package along with its development dependencies (pytest). You don't need to activate the environment, because every command below goes through `uv run`.

> If you see a warning that `VIRTUAL_ENV ... does not match the project environment`, a different virtual environment is active in your shell. Run `deactivate` and try again.

## Running the program

Run every command from the project root, the folder that contains `pyproject.toml`. There are two ways to use the program: **commands** that do one thing and exit, or an **interactive menu**.

By default, transactions are saved to `data/transactions.csv`. The file is created the first time you add a transaction. To use a different file, put `--file` *before* the command:

```bash
uv run budget-manager --file path/to/my-budget.csv list
```

### Commands

| Command | What it does |
|---------|--------------|
| `add` | Validates one transaction, assigns the next id and saves it |
| `list` | Lists all transactions in date order |
| `report` | Shows income, expenses, balance and expenses by category, per currency |

```bash
uv run budget-manager add --date 2026-03-15 --kind expense --category food --amount 18.50 --currency EUR
uv run budget-manager list
uv run budget-manager report
```

`add` requires all five options. The values follow the same [input rules](#input-rules) as the menu. If any value is invalid, nothing is saved and every problem is listed:

```
$ uv run budget-manager add --date 2026-02-29 --kind expense --category food --amount 0 --currency EUR
Not saved:
  - date '2026-02-29' is not a real calendar date
  - amount must be > 0
```

Use `--help` for details: `uv run budget-manager --help` or `uv run budget-manager add --help`.

Exit codes: `0` means success, `1` means invalid input or a data file with errors, and `2` means the command was used incorrectly (for example, a missing option).

### The menu

Run the program without a command to open the interactive menu:

```bash
uv run budget-manager
```

```

```
1) Add transaction
2) List transactions
3) Report
4) Quit
```

- **Add transaction** asks for the date, kind, category, amount and currency. Each answer is checked as soon as you type it, and you're asked again if it's invalid. The transaction is given the next id (`T001`, `T002`, ...) and saved to the file immediately.
- **List transactions** shows every transaction in date order.
- **Report** shows totals for each currency:

  ```
  EUR · 2 transactions
  ──────────────────────────────────
  Income                    2,000.00
  Expenses                    900.00
    housing                   900.00
  ──────────────────────────────────
  Balance                   1,100.00
  ```

- **Quit** exits. You can also press Ctrl-C or Ctrl-D at any time. Nothing is lost, because every transaction is saved as soon as it's added.

### Input rules

| Field    | Rule | Example |
|----------|------|---------|
| date     | `YYYY-MM-DD`, must be a real calendar date | `2026-03-15` |
| kind     | `expense` or `income` | `expense` |
| category | one of `entertainment`, `food`, `health`, `housing`, `other`, `salary`, `transport`, `utilities` | `food` |
| amount   | greater than 0, at most 2 decimal places, `.` as the decimal separator | `18.50` |
| currency | an active ISO 4217 code | `EUR` |

Leading and trailing spaces are removed, and upper/lower case doesn't matter (`eur` is stored as `EUR`).

## Data file

Transactions are stored as CSV with this header:

```
id,date,kind,category,amount,currency
T001,2026-03-01,income,salary,2000.00,EUR
T002,2026-03-05,expense,housing,900.00,EUR
```

You can edit the file by hand or in a spreadsheet program. When the program starts, it checks every row against the same rules as typed input. If any row is invalid, or a column is missing or misspelled, or an id appears twice, the program lists each problem with its row number and refuses to open the file until you fix it. This is deliberate: every save rewrites the whole file, so continuing would silently delete the bad rows.

Saves are atomic. The data is written to a temporary file first and then swapped into place, so a crash during a save never leaves a half-written file.

## Running the tests

```bash
uv run pytest        # run all tests
uv run pytest -v     # list each test with PASSED / FAILED
```

The tests are in the `tests/` folder.

## Project structure

```
budget-manager/
├── src/budget_manager/
│   ├── models.py       # Transaction dataclass, allowed categories and currencies
│   ├── validation.py   # turns raw text into a Transaction, or reports what's wrong
│   ├── services.py     # add, list and summarize (pure functions, no I/O)
│   ├── storage.py      # read and write the CSV file
│   └── cli.py          # menu, prompts and output
├── tests/              # automated tests (pytest)
├── data/               # default location of transactions.csv
├── DESIGN.md           # key design decision
├── AI_DISCLOSURE.md
└── pyproject.toml
```

See [DESIGN.md](DESIGN.md) for why every transaction, whether typed or loaded from the file, passes through the same validation function.