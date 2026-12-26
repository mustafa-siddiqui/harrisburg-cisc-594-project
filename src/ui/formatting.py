"""Display helpers shared by the pages. Pure functions, no Streamlit."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterable, List

from src.domain.transaction import Transaction, TransactionType

CENT = Decimal("0.01")


def money(amount: Decimal) -> str:
    """Format an amount as dollars, e.g. Decimal('-1234.5') -> '-$1,234.50'."""
    value = amount.quantize(CENT)
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def signed_amount(txn: Transaction) -> Decimal:
    """Income is positive, expenses negative."""
    return txn.amount if txn.type is TransactionType.INCOME else -txn.amount


def transaction_label(txn: Transaction) -> str:
    """One-line description used in pickers, e.g. '2026-05-03 · food · Groceries · -$42.50'."""
    return f"{txn.date.isoformat()} · {txn.category} · {txn.description} · {money(signed_amount(txn))}"


def transaction_rows(transactions: Iterable[Transaction]) -> List[Dict[str, Any]]:
    """Rows for the transactions table, newest first."""
    ordered = sorted(transactions, key=lambda t: (t.date, str(t.id)), reverse=True)
    return [
        {
            "Date": t.date.isoformat(),
            "Type": t.type.value,
            "Category": t.category,
            "Description": t.description,
            "Amount": money(signed_amount(t)),
        }
        for t in ordered
    ]


def error_message(exc: Exception) -> str:
    """User-facing text for an error raised by the services."""
    field = getattr(exc, "field", None)
    message = getattr(exc, "message", None)
    if field and message:
        return f"{field.replace('_', ' ').capitalize()}: {message}"
    return str(exc)
