"""Persistence tests for storage.py: saving and loading the CSV file.

Every test writes to pytest's tmp_path, a fresh temporary folder, so the real
data/transactions.csv is never touched.
"""

from budget_manager import services, storage
from budget_manager.models import FIELDS


def make_transactions():
    """Three valid transactions, including two currencies and an income."""
    raw = {"date": "2026-03-15", "kind": "expense", "category": "food",
           "amount": "18.50", "currency": "EUR"}
    transactions = services.add_transaction([], raw)
    transactions = services.add_transaction(
        transactions, {**raw, "kind": "income", "category": "salary", "amount": "2000"}
    )
    return services.add_transaction(transactions, {**raw, "currency": "usd"})


def write_csv(path, *lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


HEADER = ",".join(FIELDS)


# --- Round trip --------------------------------------------------------------


def test_saved_transactions_load_back_identical(tmp_path):
    path = tmp_path / "budget.csv"
    original = make_transactions()

    storage.save_transactions(path, original)
    result = storage.load_transactions(path)

    assert result.ok
    assert result.transactions == original  # frozen dataclasses compare by value


def test_saving_again_replaces_the_old_contents(tmp_path):
    path = tmp_path / "budget.csv"
    transactions = make_transactions()

    storage.save_transactions(path, transactions)
    storage.save_transactions(path, transactions[:1])

    assert storage.load_transactions(path).transactions == transactions[:1]


def test_save_creates_missing_folder_and_leaves_no_temp_file(tmp_path):
    path = tmp_path / "new_folder" / "budget.csv"

    storage.save_transactions(path, make_transactions())

    assert path.exists()
    assert [p.name for p in path.parent.iterdir()] == ["budget.csv"]


def test_file_is_plain_csv_with_header(tmp_path):
    path = tmp_path / "budget.csv"

    storage.save_transactions(path, make_transactions()[:1])

    assert path.read_text(encoding="utf-8").splitlines() == [
        HEADER,
        "T001,2026-03-15,expense,food,18.50,EUR",
    ]


# --- First run ----------------------------------------------------------------


def test_missing_file_is_an_empty_budget(tmp_path):
    result = storage.load_transactions(tmp_path / "does_not_exist.csv")

    assert result.ok
    assert result.transactions == []


def test_empty_file_is_an_empty_budget(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text("", encoding="utf-8")

    result = storage.load_transactions(path)

    assert result.ok
    assert result.transactions == []


# --- Files edited by hand or in Excel -------------------------------------------


def test_file_saved_by_excel_with_bom_loads(tmp_path):
    path = tmp_path / "budget.csv"
    path.write_text(
        HEADER + "\nT001,2026-03-15,expense,food,18.50,EUR\n", encoding="utf-8-sig"
    )

    result = storage.load_transactions(path)

    assert result.ok
    assert len(result.transactions) == 1


def test_bad_row_is_reported_with_its_row_number(tmp_path):
    path = tmp_path / "budget.csv"
    write_csv(
        path,
        HEADER,
        "T001,2026-03-15,expense,food,18.50,EUR",
        "T002,2026-03-16,expense,food,0,EUR",  # row 3: amount must be > 0
    )

    result = storage.load_transactions(path)

    assert not result.ok
    assert [t.id for t in result.transactions] == ["T001"]
    assert len(result.errors) == 1
    assert result.errors[0].row == 3
    assert "amount must be > 0" in str(result.errors[0])


def test_duplicate_id_is_rejected(tmp_path):
    path = tmp_path / "budget.csv"
    write_csv(
        path,
        HEADER,
        "T001,2026-03-15,expense,food,18.50,EUR",
        "T001,2026-03-16,expense,food,5.00,EUR",
    )

    result = storage.load_transactions(path)

    assert not result.ok
    assert "duplicate id 'T001' (first used on row 2)" in str(result.errors[0])


def test_misspelled_column_in_header_is_rejected(tmp_path):
    path = tmp_path / "budget.csv"
    write_csv(
        path,
        "id,date,kind,category,ammount,currency",
        "T001,2026-03-15,expense,food,18.50,EUR",
    )

    result = storage.load_transactions(path)

    assert not result.ok
    assert result.transactions == []
    message = str(result.errors[0])
    assert "missing column(s): amount" in message
    assert "unknown column(s): ammount" in message


def test_row_with_extra_value_is_rejected(tmp_path):
    path = tmp_path / "budget.csv"
    write_csv(path, HEADER, "T001,2026-03-15,expense,food,18.50,EUR,extra")

    result = storage.load_transactions(path)

    assert not result.ok
    assert "more values than the 6 columns" in str(result.errors[0])
