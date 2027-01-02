"""Unit tests for BudgetRecommender (F18)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import List, Sequence
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from src.application.budget_recommender import BudgetRecommender, Recommendations, _round_up
from src.domain.budget import Budget
from src.domain.transaction import Transaction, TransactionType
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

TODAY = datetime.date(2026, 5, 15)  # months used: Feb, Mar, Apr 2026


def expense(amount: str, category: str, day: str) -> Transaction:
    return Transaction(uuid4(), TransactionType.EXPENSE, Decimal(amount), category, "x", datetime.date.fromisoformat(day))


def income(amount: str, day: str) -> Transaction:
    return Transaction(uuid4(), TransactionType.INCOME, Decimal(amount), "salary", "x", datetime.date.fromisoformat(day))


def recommend(txns: Sequence[Transaction], today: datetime.date = TODAY,
              budgets: Sequence[Budget] = ()) -> Recommendations:
    txn_repo = MagicMock(spec=TransactionRepositoryInterface)
    txn_repo.list_all.return_value = list(txns)
    budget_repo = MagicMock(spec=BudgetRepositoryInterface)
    budget_repo.list_all.return_value = list(budgets)
    return BudgetRecommender(txn_repo, budget_repo).recommend(today)


START = income("3000.00", "2026-02-01")  # history reaches the first month used


class TestRecommendation:
    def test_median_of_three_monthly_totals_rounded_up(self) -> None:
        """Food totals 300, 412.50 (two expenses) and 350: median 350 stays 350."""
        result = recommend([START,
                            expense("300.00", "food", "2026-02-10"),
                            expense("400.00", "food", "2026-03-03"), expense("12.50", "food", "2026-03-20"),
                            expense("350.00", "food", "2026-04-28")])
        assert result.enough_history
        assert result.months == ((2026, 2), (2026, 3), (2026, 4))
        [item] = result.items
        assert item.category == "food"
        assert item.monthly_totals == (Decimal("300.00"), Decimal("412.50"), Decimal("350.00"))
        assert item.amount == Decimal("350.00")

    def test_rounds_up_to_the_next_ten(self) -> None:
        """A median of 351.20 becomes 360."""
        result = recommend([START, expense("300", "food", "2026-02-01"),
                            expense("351.20", "food", "2026-03-01"), expense("500", "food", "2026-04-01")])
        assert result.items[0].amount == Decimal("360.00")

    def test_a_month_without_spending_counts_as_zero(self) -> None:
        """Totals 0, 80 and 120 give a median of 80."""
        result = recommend([START, expense("80", "transportation", "2026-03-05"),
                            expense("120", "transportation", "2026-04-05")])
        assert result.items[0].monthly_totals == (Decimal("0"), Decimal("80"), Decimal("120"))
        assert result.items[0].amount == Decimal("80.00")

    def test_spending_in_only_one_month_gives_no_recommendation(self) -> None:
        """A single month of spending has a median of 0, so nothing is recommended."""
        assert recommend([START, expense("900", "healthcare", "2026-03-05")]).items == []

    def test_ignores_income_and_months_outside_the_window(self) -> None:
        """Income, January and the current month are left out."""
        result = recommend([income("3000", "2026-01-01"),
                            expense("999", "food", "2026-01-31"), expense("999", "food", "2026-05-01"),
                            expense("100", "food", "2026-02-01"), expense("100", "food", "2026-03-01"),
                            expense("100", "food", "2026-04-30"), income("500", "2026-03-01")])
        assert [(i.category, i.amount) for i in result.items] == [("food", Decimal("100.00"))]

    def test_categories_are_sorted_and_show_the_current_limit(self) -> None:
        """Each item carries the category's existing budget, or None."""
        txns: List[Transaction] = [START]
        for month in ("02", "03", "04"):
            txns += [expense("50", "utilities", f"2026-{month}-10"), expense("20", "entertainment", f"2026-{month}-11")]
        result = recommend(txns, budgets=[Budget("utilities", Decimal("40.00"))])
        assert [(i.category, i.amount, i.current_limit) for i in result.items] == [
            ("entertainment", Decimal("20.00"), None),
            ("utilities", Decimal("50.00"), Decimal("40.00")),
        ]


class TestHistory:
    def test_no_transactions(self) -> None:
        """With no data there is not enough history."""
        result = recommend([])
        assert not result.enough_history and result.items == []

    def test_data_starting_after_the_first_month_used(self) -> None:
        """Data from 2 February is one day short of the window."""
        result = recommend([expense("50", "food", "2026-02-02"), expense("50", "food", "2026-03-02"),
                            expense("50", "food", "2026-04-02")])
        assert not result.enough_history and result.items == []

    def test_data_starting_on_the_first_day_is_enough(self) -> None:
        """An expense on 1 February is enough history on its own."""
        result = recommend([expense("50", "food", "2026-02-01"), expense("50", "food", "2026-03-02")])
        assert result.enough_history


class TestMonths:
    @pytest.mark.parametrize("today, months", [
        (datetime.date(2027, 1, 1), ((2026, 10), (2026, 11), (2026, 12))),
        (datetime.date(2027, 2, 28), ((2026, 11), (2026, 12), (2027, 1))),
        (datetime.date(2028, 3, 31), ((2027, 12), (2028, 1), (2028, 2))),
        (datetime.date(2026, 12, 31), ((2026, 9), (2026, 10), (2026, 11))),
    ])
    def test_uses_the_three_complete_months_before_today(self, today: datetime.date, months: tuple) -> None:
        """Across year ends, the first and last day of a month, and a leap year."""
        assert recommend([], today=today).months == months


class TestRounding:
    @pytest.mark.parametrize("amount, rounded", [
        ("0.01", "10.00"), ("9.99", "10.00"), ("10.00", "10.00"), ("10.01", "20.00"), ("1234.56", "1240.00"),
    ])
    def test_round_up_examples(self, amount: str, rounded: str) -> None:
        """Round up to a multiple of 10; exact multiples are kept."""
        assert _round_up(Decimal(amount)) == Decimal(rounded)

    @given(st.decimals(min_value=Decimal("0.01"), max_value=Decimal("1000000"), places=2))
    def test_round_up_property(self, amount: Decimal) -> None:
        """The result is a multiple of 10, at least the amount, and less than 10 above it."""
        rounded = _round_up(amount)
        assert rounded % 10 == 0
        assert amount <= rounded < amount + 10
