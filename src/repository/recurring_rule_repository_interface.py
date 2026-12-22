"""RecurringRuleRepositoryInterface — storage contract for recurring rules (F11)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List
from uuid import UUID

from src.domain.recurring_rule import RecurringRule


class RecurringRuleRepositoryInterface(ABC):
    """add() and update() change in-memory state only; save() persists it."""

    @abstractmethod
    def list_all(self) -> List[RecurringRule]:
        """All rules, oldest start date first (ties by id)."""

    @abstractmethod
    def get(self, rule_id: UUID) -> RecurringRule:
        """Raises RuleNotFound if no rule has that id."""

    @abstractmethod
    def add(self, rule: RecurringRule) -> None:
        """Store a new rule. Raises ValueError if the id is already used."""

    @abstractmethod
    def update(self, rule: RecurringRule) -> None:
        """Replace the rule with the same id. Raises RuleNotFound if missing."""

    @abstractmethod
    def load(self) -> None:
        """Load rules from the backing store."""

    @abstractmethod
    def save(self) -> None:
        """Persist rules to the backing store."""
