"""Analyzer — spending summaries, category totals, and monthly trends (F8, F13)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from src.domain.date_range import DateRange
from src.domain.transaction import Transaction, TransactionType
from src.repository.transaction_repository_interface import TransactionRepositoryInterface


@dataclass(frozen=True)
class CategorySummary:
    """Aggregate total for a single category."""

    category: str
    total: Decimal


@dataclass(frozen=True)
class MonthlySummary:
    """Income/expense totals for a single calendar month."""

    year: int
    month: int
    total_income: Decimal
    total_expenses: Decimal
    net: Decimal


@dataclass(frozen=True)
class PeriodTotals:
    """Income/expense totals over a date range (or all time)."""

    total_income: Decimal
    total_expenses: Decimal
    net: Decimal


class Analyzer:
    """Read-only analytics service over all recorded transactions."""

    def __init__(self, repo: TransactionRepositoryInterface) -> None:
        self._repo = repo

    def _transactions(self, period: Optional[DateRange]) -> List[Transaction]:
        """All transactions, or only those inside ``period`` (inclusive)."""
        txns = self._repo.list_all()
        if period is None:
            return txns
        return [t for t in txns if period.contains(t.date)]

    def totals(self, period: Optional[DateRange] = None) -> PeriodTotals:
        income = Decimal("0")
        expenses = Decimal("0")
        for txn in self._transactions(period):
            if txn.type is TransactionType.INCOME:
                income += txn.amount
            elif txn.type is TransactionType.EXPENSE:
                expenses += txn.amount
        return PeriodTotals(total_income=income, total_expenses=expenses, net=income - expenses)

    def category_totals(
        self, type: TransactionType, period: Optional[DateRange] = None
    ) -> Dict[str, Decimal]:
        totals: Dict[str, Decimal] = {}
        for txn in self._transactions(period):
            if txn.type is not type:
                continue
            totals[txn.category] = totals.get(txn.category, Decimal("0")) + txn.amount
        return totals

    def highest_spending_category(
        self, period: Optional[DateRange] = None
    ) -> Optional[CategorySummary]:
        totals = self.category_totals(TransactionType.EXPENSE, period)
        if not totals:
            return None

        category, total = max(
            totals.items(),
            key=lambda item: (item[1], item[0]),  # deterministic tie-break
        )
        return CategorySummary(category=category, total=total)

    def monthly_summary(self, year: int, month: int) -> MonthlySummary:
        total_income = Decimal("0")
        total_expenses = Decimal("0")

        for txn in self._repo.list_all():
            if txn.date.year != year or txn.date.month != month:
                continue
            if txn.type is TransactionType.INCOME:
                total_income += txn.amount
            elif txn.type is TransactionType.EXPENSE:
                total_expenses += txn.amount

        return MonthlySummary(
            year=year,
            month=month,
            total_income=total_income,
            total_expenses=total_expenses,
            net=total_income - total_expenses,
        )

    def monthly_trends(self, period: Optional[DateRange] = None) -> List[MonthlySummary]:
        """One summary per month that has transactions inside ``period``.

        A month cut by the range edge only counts the days inside the range.
        """
        grouped: Dict[Tuple[int, int], Dict[str, Decimal]] = {}

        for txn in self._transactions(period):
            key = (txn.date.year, txn.date.month)
            bucket = grouped.setdefault(
                key,
                {"income": Decimal("0"), "expense": Decimal("0")},
            )
            if txn.type is TransactionType.INCOME:
                bucket["income"] += txn.amount
            elif txn.type is TransactionType.EXPENSE:
                bucket["expense"] += txn.amount

        summaries: List[MonthlySummary] = []
        for year, month in sorted(grouped.keys()):
            income = grouped[(year, month)]["income"]
            expense = grouped[(year, month)]["expense"]
            summaries.append(
                MonthlySummary(
                    year=year,
                    month=month,
                    total_income=income,
                    total_expenses=expense,
                    net=income - expense,
                )
            )
        return summaries
