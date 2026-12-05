"""Tests for analysis.py (pandas).

Expected values come from the two sample files in data/, worked out by hand:
see the comments next to each assertion.
"""

from pathlib import Path

import pytest

from budget_manager.analysis import DataFileError, load_dataset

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