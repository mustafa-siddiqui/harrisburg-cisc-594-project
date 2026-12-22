"""Unit tests for Analyzer."""

from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import uuid4
from unittest.mock import MagicMock

import pytest

from src.application.analyzer import Analyzer, CategorySummary, MonthlySummary, PeriodTotals
from src.domain.date_range import DateRange
from src.domain.transaction import Transaction, TransactionType
from src.repository.transaction_repository_interface import TransactionRepositoryInterface


def make_txn(
    txn_type: TransactionType,
    amount: str,
    category: str,
    date_str: str,
    description: str = "sample",
) -> Transaction:
    return Transaction(
        id=uuid4(),
        type=txn_type,
        amount=Decimal(amount),
        category=category,
        description=description,
        date=datetime.date.fromisoformat(date_str),
    )


class TestCategoryTotals:
    def test_category_totals_groups_expenses_by_category(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.EXPENSE, "12.50", "Food", "2026-05-01"),
            make_txn(TransactionType.EXPENSE, "7.50", "Food", "2026-05-02"),
            make_txn(TransactionType.EXPENSE, "20.00", "Transport", "2026-05-03"),
            make_txn(TransactionType.INCOME, "1000.00", "Salary", "2026-05-01"),
        ]

        analyzer = Analyzer(repo)

        assert analyzer.category_totals(TransactionType.EXPENSE) == {
            "Food": Decimal("20.00"),
            "Transport": Decimal("20.00"),
        }

    def test_category_totals_filters_by_transaction_type(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.INCOME, "2500.00", "Salary", "2026-05-01"),
            make_txn(TransactionType.INCOME, "150.25", "Freelance", "2026-05-03"),
            make_txn(TransactionType.EXPENSE, "40.00", "Food", "2026-05-04"),
        ]

        analyzer = Analyzer(repo)

        assert analyzer.category_totals(TransactionType.INCOME) == {
            "Salary": Decimal("2500.00"),
            "Freelance": Decimal("150.25"),
        }

    def test_category_totals_returns_empty_dict_on_empty_dataset(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = []

        analyzer = Analyzer(repo)

        assert analyzer.category_totals(TransactionType.EXPENSE) == {}


class TestHighestSpendingCategory:
    def test_highest_spending_category_returns_largest_expense_total(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.EXPENSE, "75.00", "Groceries", "2026-05-02"),
            make_txn(TransactionType.EXPENSE, "45.00", "Groceries", "2026-05-10"),
            make_txn(TransactionType.EXPENSE, "80.00", "Rent", "2026-05-01"),
            make_txn(TransactionType.INCOME, "2000.00", "Salary", "2026-05-01"),
        ]

        analyzer = Analyzer(repo)

        assert analyzer.highest_spending_category() == CategorySummary(
            category="Groceries", total=Decimal("120.00")
        )

    def test_highest_spending_category_returns_none_when_no_expenses_exist(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.INCOME, "2000.00", "Salary", "2026-05-01")
        ]

        analyzer = Analyzer(repo)

        assert analyzer.highest_spending_category() is None


class TestMonthlySummary:
    def test_monthly_summary_computes_income_expense_and_net_for_target_month(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.INCOME, "3000.00", "Salary", "2026-05-01"),
            make_txn(TransactionType.INCOME, "200.00", "Freelance", "2026-05-15"),
            make_txn(TransactionType.EXPENSE, "150.25", "Food", "2026-05-02"),
            make_txn(TransactionType.EXPENSE, "49.75", "Transport", "2026-05-03"),
            make_txn(TransactionType.EXPENSE, "500.00", "Rent", "2026-04-30"),
        ]

        analyzer = Analyzer(repo)

        assert analyzer.monthly_summary(2026, 5) == MonthlySummary(
            year=2026,
            month=5,
            total_income=Decimal("3200.00"),
            total_expenses=Decimal("200.00"),
            net=Decimal("3000.00"),
        )

    def test_monthly_summary_returns_zeroed_summary_when_month_has_no_data(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.EXPENSE, "50.00", "Food", "2026-05-01")
        ]

        analyzer = Analyzer(repo)

        assert analyzer.monthly_summary(2026, 6) == MonthlySummary(
            year=2026,
            month=6,
            total_income=Decimal("0"),
            total_expenses=Decimal("0"),
            net=Decimal("0"),
        )


class TestMonthlyTrends:
    def test_monthly_trends_returns_summaries_sorted_by_year_month(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = [
            make_txn(TransactionType.EXPENSE, "200.00", "Rent", "2026-05-01"),
            make_txn(TransactionType.INCOME, "1000.00", "Salary", "2026-04-01"),
            make_txn(TransactionType.EXPENSE, "150.00", "Food", "2026-04-10"),
            make_txn(TransactionType.INCOME, "1100.00", "Salary", "2026-05-15"),
            make_txn(TransactionType.EXPENSE, "75.00", "Food", "2025-12-20"),
        ]

        analyzer = Analyzer(repo)

        assert analyzer.monthly_trends() == [
            MonthlySummary(
                year=2025,
                month=12,
                total_income=Decimal("0"),
                total_expenses=Decimal("75.00"),
                net=Decimal("-75.00"),
            ),
            MonthlySummary(
                year=2026,
                month=4,
                total_income=Decimal("1000.00"),
                total_expenses=Decimal("150.00"),
                net=Decimal("850.00"),
            ),
            MonthlySummary(
                year=2026,
                month=5,
                total_income=Decimal("1100.00"),
                total_expenses=Decimal("200.00"),
                net=Decimal("900.00"),
            ),
        ]

    def test_monthly_trends_returns_empty_list_on_empty_dataset(self) -> None:
        repo = MagicMock(spec=TransactionRepositoryInterface)
        repo.list_all.return_value = []

        analyzer = Analyzer(repo)

        assert analyzer.monthly_trends() == []


# ---------------------------------------------------------------------------
# v1 (V1-5): date-range filtering (F13)
# ---------------------------------------------------------------------------



D = datetime.date
INC, EXP = TransactionType.INCOME, TransactionType.EXPENSE

# Around the edges of May 2026.
DATASET = [
    make_txn(EXP, "10.00", "food", "2026-04-30"),
    make_txn(EXP, "20.00", "food", "2026-05-01"),
    make_txn(INC, "500.00", "salary", "2026-05-15"),
    make_txn(EXP, "30.00", "housing", "2026-05-31"),
    make_txn(EXP, "40.00", "housing", "2026-06-01"),
]
MAY = DateRange(D(2026, 5, 1), D(2026, 5, 31))


def analyzer_over(txns) -> Analyzer:
    repo = MagicMock(spec=TransactionRepositoryInterface)
    repo.list_all.return_value = list(txns)
    return Analyzer(repo=repo)


class TestPeriodFiltering:
    def test_category_totals_include_both_boundary_days(self) -> None:
        assert analyzer_over(DATASET).category_totals(EXP, MAY) == {
            "food": Decimal("20.00"),
            "housing": Decimal("30.00"),
        }

    def test_single_day_range(self) -> None:
        one_day = DateRange(D(2026, 5, 31), D(2026, 5, 31))
        assert analyzer_over(DATASET).category_totals(EXP, one_day) == {"housing": Decimal("30.00")}

    def test_open_start_and_open_end(self) -> None:
        a = analyzer_over(DATASET)
        assert a.category_totals(EXP, DateRange(end=D(2026, 5, 1))) == {"food": Decimal("30.00")}
        assert a.category_totals(EXP, DateRange(start=D(2026, 5, 31))) == {"housing": Decimal("70.00")}

    def test_range_with_no_transactions(self) -> None:
        a = analyzer_over(DATASET)
        empty = DateRange(D(2027, 1, 1), D(2027, 1, 31))
        assert a.category_totals(EXP, empty) == {}
        assert a.highest_spending_category(empty) is None
        assert a.monthly_trends(empty) == []
        assert a.totals(empty) == PeriodTotals(Decimal("0"), Decimal("0"), Decimal("0"))

    @pytest.mark.parametrize("period", [None, DateRange()])
    def test_no_range_matches_v0_behavior(self, period) -> None:
        a = analyzer_over(DATASET)
        assert a.category_totals(EXP, period) == a.category_totals(EXP)
        assert a.monthly_trends(period) == a.monthly_trends()
        assert a.highest_spending_category(period) == a.highest_spending_category()

    def test_highest_category_depends_on_range(self) -> None:
        a = analyzer_over(DATASET)
        assert a.highest_spending_category(DateRange(end=D(2026, 5, 1))).category == "food"
        assert a.highest_spending_category().category == "housing"

    def test_monthly_trends_count_only_days_inside_the_range(self) -> None:
        trends = analyzer_over(DATASET).monthly_trends(DateRange(D(2026, 4, 30), D(2026, 5, 1)))
        assert [(s.year, s.month, s.total_expenses) for s in trends] == [
            (2026, 4, Decimal("10.00")),
            (2026, 5, Decimal("20.00")),
        ]

    def test_totals(self) -> None:
        a = analyzer_over(DATASET)
        assert a.totals(MAY) == PeriodTotals(Decimal("500.00"), Decimal("50.00"), Decimal("450.00"))
        assert a.totals() == PeriodTotals(Decimal("500.00"), Decimal("100.00"), Decimal("400.00"))
