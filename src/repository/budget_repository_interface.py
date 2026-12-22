"""BudgetRepositoryInterface — storage contract for budgets (F9)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from src.domain.budget import Budget


class BudgetRepositoryInterface(ABC):
    """At most one budget per category.

    set() and remove() change in-memory state only; save() persists it and
    load() reads it back, as for transactions.
    """

    @abstractmethod
    def list_all(self) -> List[Budget]:
        """All budgets, sorted by category."""

    @abstractmethod
    def get(self, category: str) -> Budget:
        """Raises BudgetNotFound if the category has no budget."""

    @abstractmethod
    def set(self, budget: Budget) -> None:
        """Create the category's budget, or replace it if one exists."""

    @abstractmethod
    def remove(self, category: str) -> None:
        """Raises BudgetNotFound if the category has no budget."""

    @abstractmethod
    def load(self) -> None:
        """Load budgets from the backing store."""

    @abstractmethod
    def save(self) -> None:
        """Persist budgets to the backing store."""
