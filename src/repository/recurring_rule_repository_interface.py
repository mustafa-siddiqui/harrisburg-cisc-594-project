"""RecurringRuleRepositoryInterface — storage contract for recurring rules (F11)."""

from __future__ import annotations

from abc import abstractmethod
from uuid import UUID

from src.domain.recurring_rule import RecurringRule
from src.repository.repository_interface import Repository


class RecurringRuleRepositoryInterface(Repository[UUID, RecurringRule]):
    """Rules keyed by id. list_all() is ordered by start date, then id.

    get() raises RuleNotFound. Rules are never deleted, only cancelled
    (D15), so there is no delete(). load() and save() follow Repository.
    """

    @abstractmethod
    def add(self, rule: RecurringRule) -> None:
        """Store a new rule. Raises ValueError if the id is already used."""

    @abstractmethod
    def update(self, rule: RecurringRule) -> None:
        """Replace the rule with the same id. Raises RuleNotFound if missing."""
