"""Unit tests for the UI display helpers."""

from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import UUID

import pytest

from src.domain.exceptions import TransactionNotFound, ValidationError
from src.domain.transaction import Transaction, TransactionType
from src.ui.formatting import error_message, money, signed_amount, transaction_label, transaction_rows


def make(type_: TransactionType, amount: str, day: int, description: str = "x", n: int = 1) -> Transaction:
    return Transaction(
        id=UUID(int=n),
        type=type_,
        amount=Decimal(amount),
        category="food",
        description=description,
        date=datetime.date(2026, 5, day),
    )


@pytest.mark.parametrize(
    "amount, expected",
    [
        ("0", "$0.00"),
        ("0.5", "$0.50"),
        ("1234.5", "$1,234.50"),
        ("-1234.5", "-$1,234.50"),
        ("999999999999.99", "$999,999,999,999.99"),
        ("-0.001", "$0.00"),  # rounds to zero; no "-$0.00"
    ],
)
def test_money(amount: str, expected: str) -> None:
    assert money(Decimal(amount)) == expected


def test_signed_amount() -> None:
    assert signed_amount(make(TransactionType.INCOME, "5", 1)) == Decimal("5")
    assert signed_amount(make(TransactionType.EXPENSE, "5", 1)) == Decimal("-5")


def test_transaction_label() -> None:
    assert transaction_label(make(TransactionType.EXPENSE, "42.5", 3, "Groceries")) == (
        "2026-05-03 · food · Groceries · -$42.50"
    )


def test_transaction_rows_newest_first() -> None:
    rows = transaction_rows([make(TransactionType.EXPENSE, "1", 1, "old", 1), make(TransactionType.INCOME, "2", 9, "new", 2)])
    assert [r["Description"] for r in rows] == ["new", "old"]
    assert rows[0] == {"Date": "2026-05-09", "Type": "income", "Category": "food", "Description": "new", "Amount": "$2.00"}


def test_error_message() -> None:
    assert error_message(ValidationError("amount", "must be greater than zero")) == "Amount: must be greater than zero"
    assert error_message(ValidationError("monthly_limit", "must not be empty")) == "Monthly limit: must not be empty"
    assert error_message(TransactionNotFound(UUID(int=7))).startswith("Transaction not found")
