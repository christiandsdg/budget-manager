import pytest

from budget_manager.cli import main

ADD_SALARY = [
    "add", "--date", "2026-03-01", "--kind", "income",
    "--category", "salary", "--amount", "2000", "--currency", "EUR",
]


def test_add_saves_transaction_to_file(tmp_path, capsys):
    data = tmp_path / "budget.csv"

    exit_code = main(["--file", str(data), *ADD_SALARY])

    assert exit_code == 0
    assert "Saved T001." in capsys.readouterr().out
    assert "T001,2026-03-01,income,salary,2000.00,EUR" in data.read_text()


def test_add_with_invalid_values_saves_nothing(tmp_path, capsys):
    data = tmp_path / "budget.csv"
    bad = [
        "add", "--date", "2026-02-29", "--kind", "expense",
        "--category", "food", "--amount", "0", "--currency", "EUR",
    ]

    exit_code = main(["--file", str(data), *bad])

    assert exit_code == 1
    errors = capsys.readouterr().err
    assert "not a real calendar date" in errors
    assert "amount must be > 0" in errors
    assert not data.exists()


def test_add_without_required_options_is_a_usage_error(tmp_path):
    with pytest.raises(SystemExit) as exit_info:
        main(["--file", str(tmp_path / "budget.csv"), "add", "--date", "2026-03-01"])

    assert exit_info.value.code == 2


def test_list_and_report_show_saved_transactions(tmp_path, capsys):
    data = tmp_path / "budget.csv"
    main(["--file", str(data), *ADD_SALARY])
    capsys.readouterr()

    assert main(["--file", str(data), "list"]) == 0
    assert "T001  2026-03-01  income   salary" in capsys.readouterr().out

    assert main(["--file", str(data), "report"]) == 0
    report = capsys.readouterr().out
    assert "EUR · 1 transaction" in report
    assert "2,000.00" in report


def test_no_command_opens_the_menu(tmp_path, monkeypatch, capsys):
    answers = iter(["4"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    assert main(["--file", str(tmp_path / "budget.csv")]) == 0
    assert "1) Add transaction" in capsys.readouterr().out
