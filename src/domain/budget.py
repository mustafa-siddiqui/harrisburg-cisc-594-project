"""Budgets and the budget status rule (F9, F10)."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

# Status thresholds as fractions of the limit (D12). Compared exactly, never
# through a rounded percentage.
WARNING_FROM = Decimal("0.8")


@dataclass(frozen=True)
class Budget:
    """A standing monthly spending limit for one category (D11)."""

    category: str
    monthly_limit: Decimal


class BudgetStatus(enum.Enum):
    """Ordered from best to worst, except NO_BUDGET, which has no limit."""

    ON_TRACK = "On Track"
    WARNING = "Warning"
    OVER = "Over"
    NO_BUDGET = "No budget"

    @property
    def severity(self) -> int:
        """0 for On Track, 1 for Warning, 2 for Over. Not defined for No budget."""
        return _SEVERITY[self]


_SEVERITY = {BudgetStatus.ON_TRACK: 0, BudgetStatus.WARNING: 1, BudgetStatus.OVER: 2}


def budget_status(spent: Decimal, limit: Optional[Decimal]) -> BudgetStatus:
    """Status of ``spent`` against a monthly ``limit`` (D12).

    - On Track: spent is below 80% of the limit
    - Warning:  spent is from 80% up to and including 100% of the limit
    - Over:     spent is above the limit
    - No budget: there is no limit (``limit`` is None)
    """
    if limit is None:
        return BudgetStatus.NO_BUDGET
    if limit <= 0:
        raise ValueError("limit must be positive")
    if spent > limit:
        return BudgetStatus.OVER
    if spent >= limit * WARNING_FROM:
        return BudgetStatus.WARNING
    return BudgetStatus.ON_TRACK


@dataclass(frozen=True)
class BudgetReport:
    """Spending in one category for one calendar month."""

    category: str
    year: int
    month: int
    limit: Optional[Decimal]
    spent: Decimal
    status: BudgetStatus

    @property
    def remaining(self) -> Optional[Decimal]:
        """Limit minus spent (negative when over), or None without a budget."""
        return None if self.limit is None else self.limit - self.spent
