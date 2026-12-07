"""Tests for analysis.py (pandas).

Expected values come from the two sample files in data/, worked out by hand:
see the comments next to each assertion.
"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager.analysis import (
    DataFileError,
    expense_ranking,
    export_reports,
    filter_transactions,
    load_dataset,
    monthly_summary,
    overview,
)

DATA = Path(__file__).parent.parent / "data"
SAMPLE = DATA / "sample_transactions.csv"
INVALID = DATA / "sample_invalid.csv"
HEADER = "id,date,kind,category,amount,currency"


# --- Loading and validation ----------------------------------------------------


def test_valid_sample_loads_every_row():
    data = load_dataset(SAMPLE)

    assert len(data.valid) == 27
    assert data.invalid.empty


def test_valid_rows_get_real_types():
    data = load_dataset(SAMPLE)
    first = data.valid.iloc[0]

    assert str(data.valid["date"].dtype).startswith("datetime64")
    assert first["id"] == "T001"
    assert first["amount_cents"] == 95000  # 950.00 EUR rent, stored as whole cents
    assert data.valid["amount_cents"].dtype == "int64"


def test_invalid_sample_splits_into_3_valid_and_12_invalid():
    data = load_dataset(INVALID)

    # Rows 2, 3 and 16 are the only clean ones; rows 4-15 each have a problem.
    assert list(data.valid["row"]) == [2, 3, 16]
    assert list(data.invalid["row"]) == list(range(4, 16))


def test_every_row_sharing_a_duplicate_id_is_excluded():
    data = load_dataset(INVALID)

    t003 = data.invalid[data.invalid["id"] == "T003"]
    assert list(t003["row"]) == [4, 5]  # both copies, not just the second one
    assert all("duplicate id 'T003' (appears 2 times)" in r for r in t003["reason"])
    assert "T003" not in set(data.valid["id"])


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        (6, "not a real calendar date"),
        (7, "YYYY-MM-DD"),
        (8, "amount must be > 0"),
        (10, "decimal separator"),
        (12, "amount is required"),
        (15, "not a valid ISO 4217 code"),
    ],
)
def test_invalid_rows_explain_why(row, expected):
    reasons = load_dataset(INVALID).invalid.set_index("row")["reason"]

    assert expected in reasons[row]


def test_row_with_several_problems_lists_them_all(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text(f"{HEADER}\nT001,2026-01-01,expense,food\n", encoding="utf-8")

    reason = load_dataset(path).invalid.iloc[0]["reason"]

    assert reason == "amount is required; currency is required"


def test_original_file_is_not_changed():
    before = INVALID.read_bytes()

    load_dataset(INVALID)

    assert INVALID.read_bytes() == before


# --- Problems with the whole file -------------------------------------------------


def test_missing_file_gives_clear_message(tmp_path):
    with pytest.raises(DataFileError, match="File not found"):
        load_dataset(tmp_path / "nope.csv")


def test_completely_empty_file_gives_clear_message(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text("", encoding="utf-8")

    with pytest.raises(DataFileError, match="is empty"):
        load_dataset(path)


def test_header_without_rows_gives_clear_message(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text(HEADER + "\n", encoding="utf-8")

    with pytest.raises(DataFileError, match="no transactions"):
        load_dataset(path)


@pytest.mark.parametrize(
    "rows",
    [
        # Only one row too long: pandas raises a ParserError.
        ["T001,2026-01-01,expense,food,5,EUR", "T002,2026-01-02,expense,food,5,EUR,extra"],
        # EVERY row too long: pandas would silently shift the columns if allowed.
        ["T001,2026-01-01,expense,food,5,EUR,extra"],
    ],
)
def test_row_with_extra_value_is_rejected_not_shifted(tmp_path, rows):
    path = tmp_path / "budget.csv"
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")

    with pytest.raises(DataFileError, match="more values than the 6 columns"):
        load_dataset(path)


def test_missing_column_is_reported_by_name(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text("id,date,kind,category,amount\nT001,2026-01-01,expense,food,5\n", encoding="utf-8")

    with pytest.raises(DataFileError, match="missing column\\(s\\): currency"):
        load_dataset(path)


# --- Overview and monthly summary ---------------------------------------------------
# Expected totals worked out by hand from data/sample_transactions.csv.


def as_records(frame):
    return frame.to_dict("records")


def test_overview_totals_each_currency_separately():
    result = overview(load_dataset(SAMPLE).valid)

    assert as_records(result) == [
        {"currency": "EUR", "transactions": 24, "income": 7350.00, "expenses": 3935.35, "balance": 3414.65},
        {"currency": "USD", "transactions": 2, "income": 300.00, "expenses": 45.00, "balance": 255.00},
        {"currency": "XCG", "transactions": 1, "income": 500.00, "expenses": 0.00, "balance": 500.00},
    ]


def test_monthly_summary_per_currency_and_month():
    result = monthly_summary(load_dataset(SAMPLE).valid)

    assert as_records(result) == [
        {"currency": "EUR", "month": "2026-01", "transactions": 7, "income": 2400.00, "expenses": 1238.90, "balance": 1161.10},
        {"currency": "EUR", "month": "2026-02", "transactions": 8, "income": 2400.00, "expenses": 1329.50, "balance": 1070.50},
        {"currency": "EUR", "month": "2026-03", "transactions": 9, "income": 2550.00, "expenses": 1366.95, "balance": 1183.05},
        {"currency": "USD", "month": "2026-01", "transactions": 1, "income": 300.00, "expenses": 0.00, "balance": 300.00},
        {"currency": "USD", "month": "2026-02", "transactions": 1, "income": 0.00, "expenses": 45.00, "balance": -45.00},
        {"currency": "XCG", "month": "2026-03", "transactions": 1, "income": 500.00, "expenses": 0.00, "balance": 500.00},
    ]


def test_month_boundary_jan_31_and_feb_1_land_in_different_months(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text(
        f"{HEADER}\nT001,2026-01-31,expense,food,10.00,EUR\nT002,2026-02-01,expense,food,20.00,EUR\n",
        encoding="utf-8",
    )

    result = monthly_summary(load_dataset(path).valid)

    assert list(result["month"]) == ["2026-01", "2026-02"]
    assert list(result["expenses"]) == [10.00, 20.00]


def test_summaries_of_no_valid_rows_are_empty(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text(f"{HEADER}\nT001,2026-01-01,expense,food,0,EUR\n", encoding="utf-8")
    valid = load_dataset(path).valid  # the only row is invalid (amount 0)

    assert overview(valid).empty
    assert monthly_summary(valid).empty


# --- Expense ranking and category share --------------------------------------------
# EUR expenses total 3935.35; that is the denominator for every EUR share.


def test_expense_ranking_highest_first_with_shares():
    result = expense_ranking(load_dataset(SAMPLE).valid)

    assert as_records(result) == [
        {"currency": "EUR", "category": "housing", "expenses": 2850.00, "share_pct": 72.42},  # 2850.00 / 3935.35
        {"currency": "EUR", "category": "food", "expenses": 346.70, "share_pct": 8.81},
        {"currency": "EUR", "category": "utilities", "expenses": 264.35, "share_pct": 6.72},
        {"currency": "EUR", "category": "health", "expenses": 165.00, "share_pct": 4.19},
        {"currency": "EUR", "category": "transport", "expenses": 163.80, "share_pct": 4.16},
        {"currency": "EUR", "category": "entertainment", "expenses": 145.50, "share_pct": 3.70},
        {"currency": "USD", "category": "other", "expenses": 45.00, "share_pct": 100.00},  # only USD expense
    ]


def test_income_is_not_part_of_the_ranking():
    result = expense_ranking(load_dataset(SAMPLE).valid)

    assert "salary" not in set(result["category"])
    assert "XCG" not in set(result["currency"])  # XCG has income only, so no expenses to rank


# --- Filtered view ------------------------------------------------------------------


def test_filter_by_month_and_category():
    valid = load_dataset(SAMPLE).valid

    result = filter_transactions(valid, month="2026-03", category="food")

    assert list(result["id"]) == ["T019", "T023"]  # the two March food expenses
    assert result["amount_cents"].sum() == 12445  # 58.35 + 66.10 = 124.45


def test_filter_by_month_only_or_category_only():
    valid = load_dataset(SAMPLE).valid

    assert len(filter_transactions(valid, month="2026-02")) == 9
    assert list(filter_transactions(valid, category="health")["id"]) == ["T011", "T021"]
    assert len(filter_transactions(valid)) == 27  # no filter: every valid row


def test_filter_input_is_cleaned_like_typed_input():
    valid = load_dataset(SAMPLE).valid

    assert list(filter_transactions(valid, category=" Health ")["id"]) == ["T011", "T021"]


def test_filter_with_no_matches_is_empty_not_an_error():
    valid = load_dataset(SAMPLE).valid

    assert filter_transactions(valid, month="2025-12").empty


@pytest.mark.parametrize("month", ["2026-3", "2026-13", "03-2026", "2026-03-01"])
def test_filter_rejects_badly_written_month(month):
    with pytest.raises(ValueError, match="YYYY-MM"):
        filter_transactions(load_dataset(SAMPLE).valid, month=month)


def test_filter_rejects_unknown_category():
    with pytest.raises(ValueError, match="unknown category 'groceries'"):
        filter_transactions(load_dataset(SAMPLE).valid, category="groceries")


# --- Export ---------------------------------------------------------------------------


def test_exported_files_read_back_with_the_same_numbers(tmp_path):
    data = load_dataset(SAMPLE)

    export_reports(data, tmp_path, source=SAMPLE)
    monthly = pd.read_csv(tmp_path / "monthly_summary.csv", dtype={"month": str})
    ranking = pd.read_csv(tmp_path / "expense_ranking.csv")

    assert list(monthly.columns) == ["currency", "month", "transactions", "income", "expenses", "balance"]
    assert as_records(monthly) == as_records(monthly_summary(data.valid))
    assert as_records(ranking) == as_records(expense_ranking(data.valid))


def test_export_writes_money_with_two_decimals(tmp_path):
    export_reports(load_dataset(SAMPLE), tmp_path, source=SAMPLE)

    first_row = (tmp_path / "monthly_summary.csv").read_text(encoding="utf-8").splitlines()[1]
    assert first_row == "EUR,2026-01,7,2400.00,1238.90,1161.10"


def test_export_lists_the_invalid_rows(tmp_path):
    export_reports(load_dataset(INVALID), tmp_path, source=INVALID)

    invalid = pd.read_csv(tmp_path / "invalid_rows.csv")
    assert list(invalid["row"]) == list(range(4, 16))


def test_export_refuses_to_overwrite_the_source_file(tmp_path):
    source = tmp_path / "monthly_summary.csv"  # same name as one of the exports
    source.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    before = source.read_bytes()

    with pytest.raises(ValueError, match="refusing to overwrite"):
        export_reports(load_dataset(source), tmp_path, source=source)

    assert source.read_bytes() == before
    