"""BudgetRepositoryInterface — storage contract for budgets (F9)."""

from __future__ import annotations

from abc import abstractmethod

from src.domain.budget import Budget
from src.repository.repository_interface import Repository


class BudgetRepositoryInterface(Repository[str, Budget]):
    """At most one budget per category, keyed by category name.

    list_all() is ordered by category. get() raises BudgetNotFound.
    load() and save() follow Repository.
    """

    @abstractmethod
    def set(self, budget: Budget) -> None:
        """Create the category's budget, or replace it if one exists."""

    @abstractmethod
    def remove(self, category: str) -> None:
        """Raises BudgetNotFound if the category has no budget."""
