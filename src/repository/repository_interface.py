"""Repository — the contract every repository in the application follows.

``K`` is the key type and ``T`` the item type: transactions are
``Repository[UUID, Transaction]``, budgets ``Repository[str, Budget]`` (keyed by
category), and recurring rules ``Repository[UUID, RecurringRule]``.

Each specific interface adds its own ways of changing items (add, update,
set, remove, delete), because those genuinely differ between repositories.
What is shared is how items are read and how the store is persisted:

- Changes stay in memory until ``save()`` is called.
- ``save()`` replaces the stored data in one step, so a failed save leaves
  the previous data intact.
- ``load()`` never writes. If the stored data cannot be read, it raises
  ``PersistenceError`` or ``UnsupportedSchemaVersion`` and keeps nothing
  from the bad data. A store that does not exist yet loads as empty.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, List, TypeVar

K = TypeVar("K")
T = TypeVar("T")


class Repository(ABC, Generic[K, T]):
    @abstractmethod
    def get(self, key: K) -> T:
        """Return the item with this key.

        Raises:
            NotFoundError: (a subclass of it) if there is no such item.
        """

    @abstractmethod
    def list_all(self) -> List[T]:
        """Every item, in the fixed order the specific interface documents."""

    @abstractmethod
    def load(self) -> None:
        """Replace the in-memory items with the stored ones. Never writes."""

    @abstractmethod
    def save(self) -> None:
        """Persist the in-memory items, replacing the stored ones atomically."""
