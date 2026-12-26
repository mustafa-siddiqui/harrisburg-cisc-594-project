"""JsonTransactionRepository — transactions stored in data/transactions.json."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.domain.exceptions import PersistenceError, TransactionNotFound
from src.domain.transaction import Transaction, TransactionType
from src.repository.json_file import read_items, write_items
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

# Version written by save(). Version 2 added "source_rule_id" (v1, F11).
SCHEMA_VERSION = 2
# Versions load() accepts. A version-1 entry has no "source_rule_id"; it is
# read as None and the file is upgraded to version 2 on the next save().
SUPPORTED_SCHEMA_VERSIONS = (1, 2)
ITEMS_KEY = "transactions"


class JsonTransactionRepository(TransactionRepositoryInterface):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._transactions: Dict[UUID, Transaction] = {}

    def add(self, txn: Transaction) -> None:
        if txn.id in self._transactions:
            raise ValueError(f"A transaction with id {txn.id} already exists")
        self._transactions[txn.id] = txn

    def get(self, txn_id: UUID) -> Transaction:
        if txn_id not in self._transactions:
            raise TransactionNotFound(transaction_id=txn_id)
        return self._transactions[txn_id]

    def list_all(self) -> List[Transaction]:
        return sorted(self._transactions.values(), key=lambda txn: (txn.date, str(txn.id)))

    def update(self, txn: Transaction) -> None:
        if txn.id not in self._transactions:
            raise TransactionNotFound(transaction_id=txn.id)
        self._transactions[txn.id] = txn

    def delete(self, txn_id: UUID) -> None:
        if txn_id not in self._transactions:
            raise TransactionNotFound(transaction_id=txn_id)
        del self._transactions[txn_id]

    def load(self) -> None:
        loaded: Dict[UUID, Transaction] = {}
        for entry in read_items(self._path, ITEMS_KEY, SUPPORTED_SCHEMA_VERSIONS) or []:
            txn = _deserialize(entry)
            if txn.id in loaded:
                raise PersistenceError(message=f"Duplicate transaction id {txn.id} in {self._path}")
            loaded[txn.id] = txn
        self._transactions = loaded

    def save(self) -> None:
        write_items(self._path, SCHEMA_VERSION, ITEMS_KEY, [_serialize(t) for t in self.list_all()])


def _serialize(txn: Transaction) -> Dict[str, Any]:
    return {
        "id": str(txn.id),
        "type": txn.type.value,
        "amount": str(txn.amount),
        "category": txn.category,
        "description": txn.description,
        "date": txn.date.isoformat(),
        "source_rule_id": str(txn.source_rule_id) if txn.source_rule_id else None,
    }


def _deserialize(entry: Any) -> Transaction:
    if not isinstance(entry, dict):
        raise PersistenceError(message="Transaction entry must be an object")
    try:
        for text_field in ("amount", "category", "description", "date"):
            if not isinstance(entry[text_field], str):
                raise TypeError(f"{text_field} must be a string")
        txn = Transaction(
            id=UUID(entry["id"]),
            type=TransactionType(entry["type"]),
            amount=Decimal(entry["amount"]),
            category=entry["category"],
            description=entry["description"],
            date=datetime.date.fromisoformat(entry["date"]),
            source_rule_id=_optional_uuid(entry.get("source_rule_id")),
        )
    except (KeyError, ValueError, TypeError, AttributeError, InvalidOperation) as e:
        raise PersistenceError(message=f"Invalid transaction entry: {e!r}") from e
    # Amounts with more than 2 decimal places still load: v0 allowed them (D21).
    if not txn.amount.is_finite() or txn.amount <= 0:
        raise PersistenceError(message=f"Transaction {txn.id} must have a positive amount")
    return txn


def _optional_uuid(value: Any) -> Optional[UUID]:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("source_rule_id must be a string or null")
    return UUID(value)
