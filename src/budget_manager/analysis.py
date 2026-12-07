"""Pandas analysis of a transaction file.

Loads the CSV into a DataFrame and splits it into valid and
invalid rows, then summarizes the valid rows per currency. Validation is not rewritten in pandas. Every row goes through
the same gate as typed input and the Practice 1 loader
(validation.build_transaction), so the rules cannot drift apart.

The original file is only ever read, never written.
"""

import re
import warnings
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from budget_manager.models import CATEGORIES, FIELDS
from budget_manager.storage import check_header
from budget_manager.validation import ValidationError, build_transaction

# Columns of the two DataFrames this module produces.
VALID_COLUMNS = ["row", "id", "date", "kind", "category", "amount_cents", "currency"]
INVALID_COLUMNS = ["row", "id", "reason"]


class DataFileError(Exception):
    """The file as a whole cannot be analysed (missing, empty, wrong columns).

    Row-level problems are NOT raised: they are collected in Dataset.invalid
    so the valid rows can still be analysed.
    """


@dataclass
class Dataset:
    """A loaded file, split into rows that can be analysed and rows that cannot."""

    valid: pd.DataFrame  # VALID_COLUMNS, real types (datetime dates, integer cents)
    invalid: pd.DataFrame  # INVALID_COLUMNS, one row per invalid record with every reason


def load_dataset(path: Path) -> Dataset:
    """Read `path`, validate every row, and return valid and invalid rows separately.

    Raises DataFileError for problems with the whole file. Rows that fail
    validation, and every row whose id appears more than once, go to `invalid`.
    """
    raw = _read_raw(path)

    # Row number as a user sees it in a text editor: line 1 is the header,
    # so the first data row (DataFrame index 0) is row 2.
    raw["row"] = raw.index + 2
    # Count each id the way validation normalizes it (" t003" and "T003" clash).
    ids = raw["id"].str.strip().str.upper()
    id_counts = ids.value_counts()

    valid_records = []
    invalid_records = []
    for record, clean_id in zip(raw.to_dict("records"), ids):
        problems = []
        transaction = None
        try:
            transaction = build_transaction(record, row=record["row"])
        except ValidationError as error:
            problems.extend(error.problems)

        # Duplicate policy: when two rows claim the same id there is no way to
        # know which one is right, so ALL of them are excluded, not just the later ones.
        if clean_id and id_counts[clean_id] > 1:
            problems.append(f"duplicate id '{clean_id}' (appears {id_counts[clean_id]} times)")

        if problems:
            invalid_records.append(
                {"row": record["row"], "id": record["id"], "reason": "; ".join(problems)}
            )
        else:
            valid_records.append(
                {
                    "row": record["row"],
                    "id": transaction.id,
                    "date": transaction.date,
                    "kind": transaction.kind.value,
                    "category": transaction.category,
                    # Whole cents keep money exact: amounts have at most 2 decimals.
                    "amount_cents": int(transaction.amount * 100),
                    "currency": transaction.currency,
                }
            )

    valid = pd.DataFrame(valid_records, columns=VALID_COLUMNS)
    valid["date"] = pd.to_datetime(valid["date"])
    # Set the type explicitly so it is still int64 when there are no valid rows.
    valid["amount_cents"] = valid["amount_cents"].astype("int64")
    invalid = pd.DataFrame(invalid_records, columns=INVALID_COLUMNS)
    return Dataset(valid=valid, invalid=invalid)


def _read_raw(path: Path) -> pd.DataFrame:
    """Read the file with every cell as text, exactly as written.

    dtype=str and keep_default_na=False stop pandas from "helping": without
    them "18.50" becomes a float, "" and "NA" become NaN, and a leading zero
    disappears — the validation gate must see the text the user wrote.
    """
    if not path.exists():
        raise DataFileError(f"File not found: {path}")
    try:
        with warnings.catch_warnings():
            # If EVERY row has one extra value, pandas would silently use the
            # first column as the index and shift all the others one place left
            # ("id" would hold dates). index_col=False stops that, but pandas
            # then only warns and drops the extra value — so make the warning an error.
            warnings.simplefilter("error", pd.errors.ParserWarning)
            raw = pd.read_csv(
                path,
                dtype=str,
                keep_default_na=False,
                index_col=False,
                # utf-8-sig also accepts files saved by Excel, which start with a hidden BOM.
                encoding="utf-8-sig",
            )
    except pd.errors.EmptyDataError:
        raise DataFileError(f"{path} is empty (no header and no transactions)") from None
    except (pd.errors.ParserError, pd.errors.ParserWarning) as error:
        # A row has more values than the header has columns.
        raise DataFileError(
            f"{path} has a row with more values than the {len(FIELDS)} columns: {error}".strip()
        ) from None

    header_problems = check_header(list(raw.columns))
    if header_problems:
        raise DataFileError(f"{path} has a bad header: " + "; ".join(header_problems))
    raw.columns = [name.strip().lower() for name in raw.columns]

    if raw.empty:
        raise DataFileError(f"{path} has a header but no transactions")
    # A row with too few values is padded with NaN; treat those cells as empty
    # so validation reports "<field> is required".
    return raw.fillna("")

# --- Summaries -------------------------------------------------------------------
# Every summary is grouped by currency first: there are no exchange rates, so
# adding EUR and USD together would produce a meaningless number.
# Totals are added up in whole cents (exact) and turned into money at the end.


def overview(valid: pd.DataFrame) -> pd.DataFrame:
    """One row per currency: number of transactions, income, expenses and balance."""
    return _totals(valid, by=["currency"])


def monthly_summary(valid: pd.DataFrame) -> pd.DataFrame:
    """One row per currency and year-month (e.g. "2026-03"): income, expenses, balance."""
    with_month = valid.assign(month=valid["date"].dt.strftime("%Y-%m"))
    return _totals(with_month, by=["currency", "month"])


def _totals(valid: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Group `valid` by the `by` columns and total income and expenses per group."""
    # Derived columns: each row's amount counts as income OR as expense, the other is 0.
    split = valid.assign(
        income_cents=valid["amount_cents"].where(valid["kind"] == "income", 0),
        expense_cents=valid["amount_cents"].where(valid["kind"] == "expense", 0),
    )
    totals = split.groupby(by, as_index=False).agg(
        transactions=("id", "count"),
        income=("income_cents", "sum"),
        expenses=("expense_cents", "sum"),
    )
    totals["balance"] = totals["income"] - totals["expenses"]
    for column in ["income", "expenses", "balance"]:
        totals[column] = totals[column] / 100  # cents -> money, e.g. 95000 -> 950.0
    return totals


def expense_ranking(valid: pd.DataFrame) -> pd.DataFrame:
    """Total spending per category, highest first, with each category's share.

    share_pct = category expenses / total expenses IN THE SAME CURRENCY * 100.
    That denominator is the currency's total expenses from valid rows only.
    If a currency's total expenses are 0, the share is missing (NaN) and is
    shown as "N/A" instead of dividing by zero.
    """
    expenses = valid[valid["kind"] == "expense"]
    ranking = expenses.groupby(["currency", "category"], as_index=False).agg(
        expenses=("amount_cents", "sum")
    )
    # transform("sum") puts each currency's total next to every one of its rows.
    currency_total = ranking.groupby("currency")["expenses"].transform("sum")
    ranking["share_pct"] = (ranking["expenses"] / currency_total.where(currency_total != 0) * 100).round(2)
    ranking["expenses"] = ranking["expenses"] / 100  # cents -> money
    # Stable sort: categories with equal spending stay in alphabetical order.
    return ranking.sort_values(
        ["currency", "expenses"], ascending=[True, False], kind="stable", ignore_index=True
    )


# --- Filtered view ----------------------------------------------------------------

MONTH_PATTERN = re.compile(r"\d{4}-(0[1-9]|1[0-2])")  # "2026-03"; month 01-12


def filter_transactions(
    valid: pd.DataFrame, month: str | None = None, category: str | None = None
) -> pd.DataFrame:
    """Valid rows for one year-month and/or one category (None = no filter on that).

    The result has the same columns as `valid`, so it can be summarized too
    (e.g. overview(filter_transactions(valid, month="2026-03"))).
    Raises ValueError for a badly written month or an unknown category.
    """
    keep = pd.Series(True, index=valid.index)  # start with every row selected

    if month is not None:
        month = month.strip()
        if not MONTH_PATTERN.fullmatch(month):
            raise ValueError(f"month '{month}' must be in YYYY-MM format, e.g. 2026-03")
        keep &= valid["date"].dt.strftime("%Y-%m") == month

    if category is not None:
        category = category.strip().lower()
        if category not in CATEGORIES:
            raise ValueError(
                f"unknown category '{category}'; choose from {', '.join(sorted(CATEGORIES))}"
            )
        keep &= valid["category"] == category

    return valid[keep].reset_index(drop=True)


# --- Export -----------------------------------------------------------------------------

EXPORT_FILES = ("monthly_summary.csv", "expense_ranking.csv", "invalid_rows.csv")


def export_reports(data: Dataset, out_dir: Path, source: Path) -> list[Path]:
    """Write the monthly summary, expense ranking and invalid rows as CSV files.

    Refuses to write any file that is the source file, so the original data
    can never be overwritten. Returns the paths written.
    """
    targets = [out_dir / name for name in EXPORT_FILES]
    for target in targets:
        if target.resolve() == source.resolve():
            raise ValueError(f"refusing to overwrite the source file {source}")

    tables = [monthly_summary(data.valid), expense_ranking(data.valid), data.invalid]
    out_dir.mkdir(parents=True, exist_ok=True)
    for table, target in zip(tables, targets):
        # Money always with 2 decimals; a missing share (no expenses) written as N/A.
        table.to_csv(target, index=False, float_format="%.2f", na_rep="N/A")
    return targets