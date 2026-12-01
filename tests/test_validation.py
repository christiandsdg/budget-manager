from datetime import date
from decimal import Decimal

import pytest

from budget_manager import services
from budget_manager.validation import (
    ValidationError,
    build_transaction,
    parse_amount,
    parse_date,
    parse_field,
)


@pytest.fixture
def raw():
    return {
        "id": "T001",
        "date": "2026-03-15",
        "kind": "expense",
        "category": "food",
        "amount": "18.50",
        "currency": "EUR",
    }


@pytest.mark.parametrize("text", ["0", "0.00", "-1", "-0.01"])
def test_amount_zero_or_negative_is_rejected(text):
    with pytest.raises(ValueError, match="> 0"):
        parse_amount(text)


def test_smallest_amount_is_accepted():
    assert parse_amount("0.01") == Decimal("0.01")


def test_amount_with_three_decimals_is_rejected():
    with pytest.raises(ValueError, match="2 decimal places"):
        parse_amount("18.505")


def test_amount_with_trailing_zero_is_accepted():
    assert parse_amount("18.500") == Decimal("18.50")


def test_amount_is_padded_to_two_decimals():
    assert str(parse_amount("18")) == "18.00"


def test_amount_with_decimal_comma_is_rejected():
    with pytest.raises(ValueError, match="decimal separator"):
        parse_amount("18,50")


@pytest.mark.parametrize("text", ["abc", "18.", ".50", "1e3"])
def test_amount_that_is_not_a_plain_number_is_rejected(text):
    with pytest.raises(ValueError, match="must be a number"):
        parse_amount(text)


def test_feb_29_in_a_leap_year_is_accepted():
    assert parse_date("2028-02-29") == date(2028, 2, 29)


def test_feb_29_in_a_non_leap_year_is_rejected():
    with pytest.raises(ValueError, match="not a real calendar date"):
        parse_date("2026-02-29")


@pytest.mark.parametrize("text", ["20260315", "2026-3-15", "15/03/2026"])
def test_date_not_in_iso_format_is_rejected(text):
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        parse_date(text)


@pytest.mark.parametrize("value", ["", "   ", None])
def test_blank_field_is_required(value):
    with pytest.raises(ValueError, match="date is required"):
        parse_field("date", value)


def test_spaces_and_case_are_normalized(raw):
    messy = {**raw, "kind": " INCOME ", "category": "Salary", "currency": "eur"}

    t = build_transaction(messy)

    assert (t.kind, t.category, t.currency) == ("income", "salary", "EUR")


def test_unknown_category_and_currency_are_rejected():
    with pytest.raises(ValueError, match="unknown category"):
        parse_field("category", "groceries")
    with pytest.raises(ValueError, match="not a valid ISO 4217 code"):
        parse_field("currency", "XYZ")


def test_all_problems_in_one_record_are_reported_together(raw):
    bad = {**raw, "amount": "0", "currency": "XYZ"}

    with pytest.raises(ValidationError) as error:
        build_transaction(bad, row=4)

    assert len(error.value.problems) == 2
    assert str(error.value).startswith("Row 4: ")


def test_next_id_after_gap_uses_highest_number(raw):
    transactions = [
        build_transaction({**raw, "id": "T001"}),
        build_transaction({**raw, "id": "T005"}),
    ]

    assert services.next_id(transactions) == "T006"


def test_next_id_after_T999_is_T1000(raw):
    transactions = [build_transaction({**raw, "id": "T999"})]

    assert services.next_id(transactions) == "T1000"