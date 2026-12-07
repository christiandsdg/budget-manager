import argparse
import sys
from pathlib import Path

from budget_manager import analysis, services, storage
from budget_manager.models import CATEGORIES, Kind, Transaction
from budget_manager.validation import ValidationError, parse_field

DEFAULT_FILE = Path("data/transactions.csv")

MENU = """
1) Add transaction
2) List transactions
3) Report
4) Quit"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="budget-manager",
        description="Personal budget manager. Run without a command for the interactive menu.",
    )
    parser.add_argument(
        "--file", type=Path, default=DEFAULT_FILE, help=f"CSV file to use (default: {DEFAULT_FILE})"
    )
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    add = commands.add_parser("add", help="add one transaction and save it")
    add.add_argument("--date", required=True, help="YYYY-MM-DD")
    add.add_argument("--kind", required=True, help=" or ".join(k.value for k in Kind))
    add.add_argument("--category", required=True, help=", ".join(sorted(CATEGORIES)))
    add.add_argument("--amount", required=True, help="e.g. 18.50")
    add.add_argument("--currency", required=True, help="ISO code, e.g. EUR")

    commands.add_parser("list", help="list all transactions in date order")
    commands.add_parser("report", help="show income, expenses and balance per currency")

    # Release 2 (pandas). These read the file but never write to it, and they
    # still work when some rows are invalid: those rows are listed and skipped.
    commands.add_parser(
        "analyze", help="overview, monthly summary and expense ranking (pandas)"
    )
    filter_ = commands.add_parser("filter", help="show transactions for a month and/or category")
    filter_.add_argument("--month", help="year-month, e.g. 2026-03")
    filter_.add_argument("--category", help=", ".join(sorted(CATEGORIES)))
    export = commands.add_parser("export", help="save the summaries as CSV files")
    export.add_argument(
        "--out-dir", type=Path, default=Path("reports"), help="folder to write to (default: reports)"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path: Path = args.file

    if args.command in ("analyze", "filter", "export"):
        return run_analysis(args)

    result = storage.load_transactions(path)
    if not result.ok:
        print(f"Cannot open {path} — fix these rows first:", file=sys.stderr)
        for error in result.errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    transactions = result.transactions

    if args.command == "add":
        raw = {field: getattr(args, field) for field in PROMPTS}
        return 0 if save_new(transactions, raw, path) else 1
    if args.command == "list":
        show_list(transactions)
        return 0
    if args.command == "report":
        show_report(transactions)
        return 0
    return run_menu(transactions, path)


def run_analysis(args: argparse.Namespace) -> int:
    """Run one of the pandas commands. Returns the exit code."""
    try:
        data = analysis.load_dataset(args.file)
        if args.command == "analyze":
            show_analysis(data)
        elif args.command == "filter":
            show_filtered(data, args.month, args.category)
        else:
            written = analysis.export_reports(data, args.out_dir, source=args.file)
            for target in written:
                print(f"Wrote {target}")
    except (analysis.DataFileError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def show_analysis(data: analysis.Dataset) -> None:
    show_invalid(data.invalid)
    if data.valid.empty:
        print("No valid transactions to analyze.")
        return
    show_table("Overview (per currency)", analysis.overview(data.valid))
    show_table("Monthly summary", analysis.monthly_summary(data.valid))
    ranking = analysis.expense_ranking(data.valid)
    show_table("Expense ranking (share = % of that currency's total expenses)", ranking)
    for currency in sorted(set(data.valid["currency"]) - set(ranking["currency"])):
        print(f"{currency}: category share N/A (no expenses)")


def show_filtered(data: analysis.Dataset, month: str | None, category: str | None) -> None:
    show_invalid(data.invalid)
    rows = analysis.filter_transactions(data.valid, month=month, category=category)
    if rows.empty:
        print("No transactions match that filter.")
        return
    readable = rows.assign(
        date=rows["date"].dt.strftime("%Y-%m-%d"), amount=rows["amount_cents"] / 100
    )[["id", "date", "kind", "category", "amount", "currency"]]
    show_table(f"{len(rows)} matching transaction(s)", readable)
    show_table("Totals for this selection", analysis.overview(rows))


def show_invalid(invalid) -> None:
    if not invalid.empty:
        show_table(f"Skipped {len(invalid)} invalid row(s)", invalid)


def show_table(title: str, table) -> None:
    print(f"\n{title}")
    print(table.to_string(index=False, float_format="{:,.2f}".format, na_rep="N/A"))


def run_menu(transactions: list[Transaction], path: Path) -> int:
    print(f"Loaded {len(transactions)} transaction(s) from {path}.")
    try:
        while True:
            print(MENU)
            choice = input("Choose 1-4: ").strip()
            if choice == "1":
                transactions = add_flow(transactions, path)
            elif choice == "2":
                show_list(transactions)
            elif choice == "3":
                show_report(transactions)
            elif choice == "4":
                return 0
            else:
                print(f"'{choice}' is not an option — enter 1, 2, 3 or 4.")
    except (EOFError, KeyboardInterrupt):
        print()
        return 0


PROMPTS = {
    "date": "Date (YYYY-MM-DD): ",
    "kind": f"Kind ({' / '.join(k.value for k in Kind)}): ",
    "category": f"Category ({', '.join(sorted(CATEGORIES))}): ",
    "amount": "Amount (e.g. 18.50): ",
    "currency": "Currency (ISO code, e.g. EUR): ",
}


def ask(field: str) -> str:
    while True:
        answer = input(PROMPTS[field])
        try:
            parse_field(field, answer)
            return answer
        except ValueError as problem:
            print(f"  ✗ {problem}. Try again.")


def add_flow(transactions: list[Transaction], path: Path) -> list[Transaction]:
    raw = {field: ask(field) for field in PROMPTS}
    return save_new(transactions, raw, path) or transactions


def save_new(
    transactions: list[Transaction], raw: dict[str, str], path: Path
) -> list[Transaction] | None:
    try:
        updated = services.add_transaction(transactions, raw)
    except ValidationError as error:
        print("Not saved:", file=sys.stderr)
        for problem in error.problems:
            print(f"  - {problem}", file=sys.stderr)
        return None

    storage.save_transactions(path, updated)
    print(f"Saved {updated[-1].id}.")
    return updated


def show_list(transactions: list[Transaction]) -> None:
    if not transactions:
        print("No transactions yet.")
        return
    print(f"{'ID':<6}{'Date':<12}{'Kind':<9}{'Category':<15}{'Amount':>12}  Cur")
    for t in services.list_transactions(transactions):
        print(
            f"{t.id:<6}{t.date.isoformat():<12}{t.kind.value:<9}"
            f"{t.category:<15}{t.amount:>12,.2f}  {t.currency}"
        )


def show_report(transactions: list[Transaction]) -> None:
    summaries = services.summarize(transactions)
    if not summaries:
        print("No transactions yet.")
        return
    width = 34
    rule = "─" * width

    def line(label: str, amount) -> str:
        return f"{label:<{width - 14}}{amount:>14,.2f}"

    for s in summaries.values():
        noun = "transaction" if s.count == 1 else "transactions"
        print(f"\n{s.currency} · {s.count} {noun}")
        print(rule)
        print(line("Income", s.income))
        print(line("Expenses", s.expenses))
        for category, amount in sorted(s.expenses_by_category.items()):
            print(line(f"  {category}", amount))
        print(rule)
        print(line("Balance", s.balance))


if __name__ == "__main__":
    raise SystemExit(main())
