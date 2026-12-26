"""TransactionRepositoryInterface — storage contract for transactions."""

from __future__ import annotations

from abc import abstractmethod
from uuid import UUID

from src.domain.transaction import Transaction
from src.repository.repository_interface import Repository


class TransactionRepositoryInterface(Repository[UUID, Transaction]):
    """Transactions keyed by id. list_all() is ordered by date, then id.

    get() raises TransactionNotFound. load() and save() follow Repository.
    """

    @abstractmethod
    def add(self, txn: Transaction) -> None:
        """Store a new transaction. Raises ValueError if the id is already used."""

    @abstractmethod
    def update(self, txn: Transaction) -> None:
        """Replace the stored transaction that has the same id.

        Raises:
            TransactionNotFound: If no transaction has that id.
        """

    @abstractmethod
    def delete(self, txn_id: UUID) -> None:
        """Remove a transaction.

        Raises:
            TransactionNotFound: If no transaction has that id.
        """
