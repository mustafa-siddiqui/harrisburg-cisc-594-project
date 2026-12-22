"""BudgetService — manage monthly budgets and report their status (F9, F10)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from src.domain.budget import Budget, BudgetReport, budget_status
from src.domain.date_range import DateRange
from src.domain.exceptions import ValidationError
from src.domain.transaction import TransactionType
from src.domain.validator import Validator
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface


class BudgetService:
    def __init__(
        self,
        budgets: BudgetRepositoryInterface,
        transactions: TransactionRepositoryInterface,
        validator: Validator,
    ) -> None:
        self._budgets = budgets
        self._transactions = transactions
        self._validator = validator

    # --- Managing budgets (F9) -------------------------------------------------

    def list_budgets(self) -> List[Budget]:
        return self._budgets.list_all()

    def set_budget(self, category: str, monthly_limit: str) -> Budget:
        """Create or replace the budget for ``category``, then save.

        The limit follows the same rules as a transaction amount: a positive
        number with at most 2 decimal places.

        Raises:
            ValidationError: field "category" or "monthly_limit".
        """
        valid_category = self._validator.validate_category(category)
        try:
            limit = self._validator.validate_amount(monthly_limit)
        except ValidationError as e:
            raise ValidationError(field="monthly_limit", message=e.message) from e
        budget = Budget(category=valid_category, monthly_limit=limit)
        self._budgets.set(budget)
        self._budgets.save()
        return budget

    def remove_budget(self, category: str) -> None:
        """Remove the category's budget, then save.

        Raises:
            BudgetNotFound: if the category has no budget.
        """
        self._budgets.remove(category)
        self._budgets.save()

    # --- Status (F10) ----------------------------------------------------------

    def statuses(self, year: int, month: int) -> List[BudgetReport]:
        """One report per category for a calendar month.

        Every budgeted category is included, even with no spending. A category
        with spending but no budget is included as "No budget". Only expenses
        count. Budgeted categories come first, alphabetically, then the rest.
        """
        if not 1 <= month <= 12:
            raise ValidationError(field="month", message="must be between 1 and 12")
        spent = self._spending_by_month().get((year, month), {})
        limits = {b.category: b.monthly_limit for b in self._budgets.list_all()}

        reports = [
            BudgetReport(category, year, month, limit, spent.get(category, Decimal("0")),
                         budget_status(spent.get(category, Decimal("0")), limit))
            for category, limit in sorted(limits.items())
        ]
        reports += [
            BudgetReport(category, year, month, None, amount, budget_status(amount, None))
            for category, amount in sorted(spent.items())
            if category not in limits
        ]
        return reports

    def statuses_for(self, period: DateRange) -> List[BudgetReport]:
        """Reports for every calendar month the range touches, oldest first.

        Each month is evaluated as a whole month, even if the range covers only
        part of it, because limits are monthly (D23). An open start or end is
        bounded by the earliest or latest transaction; with no transactions an
        open range has no months.
        """
        first, last = self._bounds(period)
        if first is None or last is None:
            return []
        reports: List[BudgetReport] = []
        for year, month in _months_between(first, last):
            reports += self.statuses(year, month)
        return reports

    # --- Helpers ---------------------------------------------------------------

    def _spending_by_month(self) -> Dict[Tuple[int, int], Dict[str, Decimal]]:
        grouped: Dict[Tuple[int, int], Dict[str, Decimal]] = {}
        for txn in self._transactions.list_all():
            if txn.type is not TransactionType.EXPENSE:
                continue
            month = grouped.setdefault((txn.date.year, txn.date.month), {})
            month[txn.category] = month.get(txn.category, Decimal("0")) + txn.amount
        return grouped

    def _bounds(self, period: DateRange) -> Tuple[Optional[datetime.date], Optional[datetime.date]]:
        dates = [t.date for t in self._transactions.list_all()]
        first = period.start or (min(dates) if dates else None)
        last = period.end or (max(dates) if dates else None)
        return first, last


def _months_between(first: datetime.date, last: datetime.date) -> List[Tuple[int, int]]:
    """(year, month) for every month from first's month to last's month."""
    months = []
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        months.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months

