from datetime import date
from decimal import Decimal

import pytest

from budget_manager import services


@pytest.fixture
def raw():
    return {
        "date": "2026-03-15",
        "kind": "expense",
        "category": "food",
        "amount": "18.50",
        "currency": "EUR",
    }


def test_first_transaction_gets_id_T001(raw):
    result = services.add_transaction([], raw)

    assert len(result) == 1
    assert result[0].id == "T001"
    assert result[0].amount == Decimal("18.50")


def test_add_returns_new_list_and_leaves_original_alone(raw):
    first = services.add_transaction([], raw)
    second = services.add_transaction(first, raw)

    assert [t.id for t in second] == ["T001", "T002"]
    assert len(first) == 1  # the original list was not changed


def test_list_is_sorted_by_date(raw):
    transactions = services.add_transaction([], {**raw, "date": "2026-03-20"})
    transactions = services.add_transaction(transactions, {**raw, "date": "2026-03-01"})

    ordered = services.list_transactions(transactions)

    assert [t.date for t in ordered] == [date(2026, 3, 1), date(2026, 3, 20)]


def test_summary_totals(raw):
    transactions = services.add_transaction(
        [], {**raw, "kind": "income", "category": "salary", "amount": "2000.00"}
    )
    transactions = services.add_transaction(
        transactions, {**raw, "category": "housing", "amount": "900.00"}
    )
    transactions = services.add_transaction(
        transactions, {**raw, "category": "food", "amount": "150.25"}
    )

    summary = services.summarize(transactions)["EUR"]

    assert summary.count == 3
    assert summary.income == Decimal("2000.00")
    assert summary.expenses == Decimal("1050.25")
    assert summary.balance == Decimal("949.75")
    assert summary.expenses_by_category == {
        "housing": Decimal("900.00"),
        "food": Decimal("150.25"),
    }