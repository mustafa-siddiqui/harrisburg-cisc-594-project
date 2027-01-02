"""ForecastService — month-end spending forecast per category, with early budget warnings (F15)."""

from __future__ import annotations

import calendar
import datetime
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Set, Tuple

from src.domain.transaction import TransactionType
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

HISTORY_MONTHS = 3
MIN_HISTORY_MONTHS = 2
CENT = Decimal("0.01")


@dataclass(frozen=True)
class CategoryForecast:
    """Forecast for one category this month.

    ``projected`` is None when there is not enough data to forecast.
    ``projected_over`` is True when the category has a budget, is not over it
    yet, and is forecast to end the month above it.
    """

    category: str
    spent: Decimal
    projected: Optional[Decimal]
    limit: Optional[Decimal]

    @property
    def projected_over(self) -> bool:
        return (self.limit is not None and self.projected is not None
                and self.spent <= self.limit < self.projected)


@dataclass(frozen=True)
class Forecast:
    """This month's forecast. ``history_months`` are the earlier months used, oldest first."""

    year: int
    month: int
    days_elapsed: int
    days_in_month: int
    history_months: Tuple[Tuple[int, int], ...]
    items: List[CategoryForecast]

    @property
    def enough_data(self) -> bool:
        return len(self.history_months) >= MIN_HISTORY_MONTHS


class ForecastService:
    def __init__(
        self,
        transactions: TransactionRepositoryInterface,
        budgets: BudgetRepositoryInterface,
    ) -> None:
        self._transactions = transactions
        self._budgets = budgets

    def forecast(self, today: datetime.date) -> Forecast:
        """Forecast each category's expenses at the end of ``today``'s month.

        ``projected = spent so far + usual rest of the month``. Spent so far
        counts this month's expenses dated up to and including today. The
        usual rest of the month is the average, over up to 3 earlier complete
        months, of the category's expenses dated after today's day of the
        month (and no later than this month's last day). So a bill paid on
        the 1st is not projected again, and a category running high this
        month shows it through what was already spent.

        An earlier month is used only if the data covers all of it (the
        earliest transaction is on or before its first day). With fewer than
        2 such months nothing is projected.

        Categories listed: every category with a budget, with spending this
        month, or with spending in the months used; alphabetical.
        """
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        all_txns = self._transactions.list_all()
        earliest = min((t.date for t in all_txns), default=None)
        history = tuple(
            (y, m) for y, m in _previous_months(today, HISTORY_MONTHS)
            if earliest is not None and earliest <= datetime.date(y, m, 1)
        )

        spent: Dict[str, Decimal] = {}
        rest: Dict[str, Decimal] = {}
        seen_in_history: Set[str] = set()
        for txn in all_txns:
            if txn.type is not TransactionType.EXPENSE:
                continue
            key = (txn.date.year, txn.date.month)
            if key == (today.year, today.month) and txn.date <= today:
                spent[txn.category] = spent.get(txn.category, Decimal("0")) + txn.amount
            elif key in history:
                seen_in_history.add(txn.category)
                if today.day < txn.date.day <= days_in_month:
                    rest[txn.category] = rest.get(txn.category, Decimal("0")) + txn.amount

        limits = {b.category: b.monthly_limit for b in self._budgets.list_all()}
        enough = len(history) >= MIN_HISTORY_MONTHS
        categories: Set[str] = set(limits) | set(spent) | seen_in_history
        items: List[CategoryForecast] = []
        for category in sorted(categories):
            so_far = spent.get(category, Decimal("0"))
            projected: Optional[Decimal] = None
            if enough:
                usual_rest = rest.get(category, Decimal("0")) / Decimal(len(history))
                projected = (so_far + usual_rest).quantize(CENT, rounding=ROUND_HALF_UP)
            items.append(CategoryForecast(category, so_far, projected, limits.get(category)))

        return Forecast(today.year, today.month, today.day, days_in_month, history, items)


def _previous_months(today: datetime.date, count: int) -> List[Tuple[int, int]]:
    """The ``count`` calendar months before today's month, oldest first."""
    months: List[Tuple[int, int]] = []
    year, month = today.year, today.month
    for _ in range(count):
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
        months.append((year, month))
    return months[::-1]
