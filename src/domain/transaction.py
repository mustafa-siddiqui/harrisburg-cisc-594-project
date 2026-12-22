"""Transaction dataclass and TransactionType enum."""

from __future__ import annotations

import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID


class TransactionType(Enum):
    INCOME = "income"
    EXPENSE = "expense"


class Transaction:
    """Record of a single financial transaction.

    ``source_rule_id`` is the id of the recurring rule that generated this
    transaction, or None if the user entered it (schema 2, F11).
    """

    def __init__(
        self,
        id: UUID,
        type: TransactionType,
        amount: Decimal,
        category: str,
        description: str,
        date: datetime.date,
        source_rule_id: Optional[UUID] = None,
    ) -> None:
        self.id = id
        self.type = type
        self.amount = amount
        self.category = category
        self.description = description
        self.date = date
        self.source_rule_id = source_rule_id

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Transaction):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        return (
            f"Transaction(id={self.id!r}, type={self.type!r}, "
            f"amount={self.amount!r}, category={self.category!r}, "
            f"description={self.description!r}, date={self.date!r}, "
            f"source_rule_id={self.source_rule_id!r})"
        )
