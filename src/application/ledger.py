"""Ledger — records, edits, retrieves, lists, and deletes transactions (F1, F2, F4, F12)."""

from __future__ import annotations

from typing import List, Optional
from uuid import UUID, uuid4

from src.domain.date_range import DateRange
from src.domain.exceptions import ValidationError
from src.domain.transaction import Transaction
from src.domain.validator import Validator
from src.repository.transaction_repository_interface import (
    TransactionRepositoryInterface,
)


class Ledger:
    def __init__(
        self,
        repo: TransactionRepositoryInterface,
        validator: Validator,
    ) -> None:
        self._repo = repo
        self._validator = validator

    def record(
        self,
        type: str,
        amount: str,
        category: str,
        description: str,
        date: str,
    ) -> Transaction:
        """Validate raw inputs, build a Transaction, save it, and return it."""
        validated_type = self._validator.validate_type(type)
        validated_amount = self._validator.validate_amount(amount)
        validated_category = self._validator.validate_category(category)
        validated_description = self._validator.validate_description(description)
        validated_date = self._validator.validate_date(date)

        txn = Transaction(
            id=uuid4(),
            type=validated_type,
            amount=validated_amount,
            category=validated_category,
            description=validated_description,
            date=validated_date,
        )

        self._repo.add(txn)
        self._repo.save()
        return txn

    def update(
        self,
        txn_id: UUID,
        *,
        type: str,
        amount: str,
        category: str,
        description: str,
        date: str,
    ) -> Transaction:
        """Replace every editable field of a transaction, then save (F12, D5).

        All fields are validated before anything changes, so a failed edit
        leaves both memory and the file untouched. The id and the link to a
        recurring rule (source_rule_id) are kept.

        Raises:
            ValidationError: If txn_id is not a UUID or any field is invalid.
            TransactionNotFound: If no transaction has that id.
        """
        if not isinstance(txn_id, UUID):
            raise ValidationError(field="id", message="must be a UUID")
        existing = self._repo.get(txn_id)

        edited = Transaction(
            id=existing.id,
            type=self._validator.validate_type(type),
            amount=self._validator.validate_amount(amount),
            category=self._validator.validate_category(category),
            description=self._validator.validate_description(description),
            date=self._validator.validate_date(date),
            source_rule_id=existing.source_rule_id,
        )
        self._repo.update(edited)
        self._repo.save()
        return edited

    def list_all(self, period: Optional[DateRange] = None) -> List[Transaction]:
        """Return all transactions, or only those inside ``period`` (F13)."""
        txns = self._repo.list_all()
        if period is None:
            return txns
        return [t for t in txns if period.contains(t.date)]

    def get(self, txn_id: UUID) -> Transaction:
        """Retrieve a single transaction by UUID."""
        if not isinstance(txn_id, UUID):
            raise ValidationError(field="id", message="must be a UUID")

        return self._repo.get(txn_id)

    def delete(self, txn_id: UUID) -> None:
        """Delete a transaction by UUID and save the repository."""
        if not isinstance(txn_id, UUID):
            raise ValidationError(field="id", message="must be a UUID")

        self._repo.delete(txn_id)
        self._repo.save()
