"""BudgetRecommender — suggest a monthly budget per category from recent spending (F18)."""

from __future__ import annotations

import datetime
import statistics
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal
from typing import Dict, List, Optional, Tuple

from src.domain.transaction import TransactionType
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

MONTHS = 3
ROUND_TO = Decimal("10")


@dataclass(frozen=True)
class BudgetRecommendation:
    """A suggested limit for one category, and the monthly totals it is based on."""

    category: str
    amount: Decimal
    current_limit: Optional[Decimal]
    monthly_totals: Tuple[Decimal, ...]


@dataclass(frozen=True)
class Recommendations:
    """The months used, and either the recommendations or why there are none yet.

    ``enough_history`` is False when the data starts after the first of the
    months used; ``items`` is then empty.
    """

    months: Tuple[Tuple[int, int], ...]
    enough_history: bool
    items: List[BudgetRecommendation]


class BudgetRecommender:
    def __init__(
        self,
        transactions: TransactionRepositoryInterface,
        budgets: BudgetRepositoryInterface,
    ) -> None:
        self._transactions = transactions
        self._budgets = budgets

    def recommend(self, today: datetime.date) -> Recommendations:
        """Recommend a limit for each category with regular spending.

        Uses the 3 complete calendar months before ``today``'s month. A
        category's recommendation is the median of its monthly expense totals
        over those months (a month with no spending counts as 0), rounded up
        to the next $10. Categories whose median is 0, meaning they had
        spending in at most one of the months, get no recommendation.

        There is enough history only if the earliest transaction of any kind
        is on or before the first day of the first month used; otherwise
        months before the user started would wrongly count as 0.
        """
        months = _previous_months(today, MONTHS)
        all_txns = self._transactions.list_all()
        first_day = datetime.date(months[0][0], months[0][1], 1)
        if not all_txns or min(t.date for t in all_txns) > first_day:
            return Recommendations(months=months, enough_history=False, items=[])

        totals: Dict[str, Dict[Tuple[int, int], Decimal]] = {}
        for txn in all_txns:
            key = (txn.date.year, txn.date.month)
            if txn.type is TransactionType.EXPENSE and key in months:
                by_month = totals.setdefault(txn.category, {})
                by_month[key] = by_month.get(key, Decimal("0")) + txn.amount

        limits = {b.category: b.monthly_limit for b in self._budgets.list_all()}
        items: List[BudgetRecommendation] = []
        for category in sorted(totals):
            monthly = tuple(totals[category].get(m, Decimal("0")) for m in months)
            median = statistics.median(monthly)
            if median > 0:
                items.append(BudgetRecommendation(
                    category=category,
                    amount=_round_up(median),
                    current_limit=limits.get(category),
                    monthly_totals=monthly,
                ))
        return Recommendations(months=months, enough_history=True, items=items)


def _previous_months(today: datetime.date, count: int) -> Tuple[Tuple[int, int], ...]:
    """The ``count`` calendar months before today's month, oldest first."""
    months: List[Tuple[int, int]] = []
    year, month = today.year, today.month
    for _ in range(count):
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
        months.append((year, month))
    return tuple(reversed(months))


def _round_up(amount: Decimal) -> Decimal:
    """Round up to the next multiple of $10; a multiple of $10 stays as it is."""
    return ((amount / ROUND_TO).to_integral_value(rounding=ROUND_CEILING) * ROUND_TO).quantize(Decimal("0.01"))
