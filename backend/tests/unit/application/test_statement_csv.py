"""A confirmed statement's rows written as a record file."""

from __future__ import annotations

from finbot.application.statement_import_service import statement_csv


def test_debits_are_negative_and_lines_moving_no_money_are_left_out() -> None:
    values = {
        "transactions.001.date": "2025-07-01",
        "transactions.001.description": "Balance brought forward",
        "transactions.001.balance": "1000.00",
        "transactions.002.date": "2025-07-03",
        "transactions.002.description": "ATM, Gulberg",
        "transactions.002.debit": "250.00",
        "transactions.002.balance": "750.00",
        "transactions.003.date": "2025-07-09",
        "transactions.003.description": "IBFT from A. Khan",
        "transactions.003.credit": "1200.50",
    }

    assert statement_csv(values).decode().splitlines() == [
        "Date,Description,Amount,Balance",
        '2025-07-03,"ATM, Gulberg",-250.00,750.00',
        "2025-07-09,IBFT from A. Khan,1200.50,",
    ]
