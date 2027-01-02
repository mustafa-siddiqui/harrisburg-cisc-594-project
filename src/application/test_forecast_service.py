"""Unit tests for ForecastService (F15)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Dict, List, Sequence
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.application.forecast_service import CategoryForecast, Forecast, ForecastService
from src.domain.budget import Budget
from src.domain.transaction import Transaction, TransactionType
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

D = datetime.date


def expense(amount: str, category: str, day: datetime.date) -> Transaction:
    return Transaction(uuid4(), TransactionType.EXPENSE, Decimal(amount), category, "x", day)


def income(amount: str, day: datetime.date) -> Transaction:
    return Transaction(uuid4(), TransactionType.INCOME, Decimal(amount), "salary", "x", day)


def forecast(txns: Sequence[Transaction], today: datetime.date, budgets: Sequence[Budget] = ()) -> Forecast:
    txn_repo = MagicMock(spec=TransactionRepositoryInterface)
    txn_repo.list_all.return_value = list(txns)
    budget_repo = MagicMock(spec=BudgetRepositoryInterface)
    budget_repo.list_all.return_value = list(budgets)
    return ForecastService(txn_repo, budget_repo).forecast(today)


def item(result: Forecast, category: str) -> CategoryForecast:
    return next(i for i in result.items if i.category == category)


# History for May 2026: Feb, Mar and Apr, data from 1 Feb.
# Food on the 14th of each month: 280 + 310 + 300 = 890, an average of 296.67 a month.
HISTORY: List[Transaction] = [
    income("3000", D(2026, 2, 1)),
    expense("280", "food", D(2026, 2, 14)),
    expense("310", "food", D(2026, 3, 14)),
    expense("300", "food", D(2026, 4, 14)),
]


class TestForecast:
    def test_mid_month_hand_calculation(self) -> None:
        """May 10: 200 spent, and the 14th's food usually follows: 200 + 890/3 = 496.67, over a 450 budget."""
        result = forecast(HISTORY + [expense("200", "food", D(2026, 5, 3))], D(2026, 5, 10),
                          budgets=[Budget("food", Decimal("450"))])
        assert result.history_months == ((2026, 2), (2026, 3), (2026, 4))
        assert (result.days_elapsed, result.days_in_month) == (10, 31)
        food = item(result, "food")
        assert (food.spent, food.projected, food.limit) == (Decimal("200"), Decimal("496.67"), Decimal("450"))
        assert food.projected_over

    def test_first_day_is_the_usual_month(self) -> None:
        """May 1 with nothing spent forecasts the usual month: 296.67."""
        food = item(forecast(HISTORY, D(2026, 5, 1)), "food")
        assert (food.spent, food.projected) == (Decimal("0"), Decimal("296.67"))

    def test_after_the_usual_spending_day_only_spending_counts(self) -> None:
        """May 20: the 14th has passed, so nothing more is expected."""
        food = item(forecast(HISTORY + [expense("150", "food", D(2026, 5, 14))], D(2026, 5, 20)), "food")
        assert food.projected == Decimal("150.00")

    def test_last_day_is_what_was_spent(self) -> None:
        """On the last day nothing remains, so the forecast equals spending."""
        food = item(forecast(HISTORY + [expense("123.45", "food", D(2026, 5, 2))], D(2026, 5, 31)), "food")
        assert food.projected == Decimal("123.45")

    def test_a_bill_paid_on_the_first_is_not_projected_again(self) -> None:
        """Rent paid on 1 May is the whole month's rent, so a 1200 budget gets no warning."""
        rent = [expense("1200", "housing", D(2026, m, 1)) for m in (2, 3, 4, 5)]
        housing = item(forecast(rent, D(2026, 5, 1), budgets=[Budget("housing", Decimal("1200"))]), "housing")
        assert housing.projected == Decimal("1200.00")
        assert not housing.projected_over

    def test_budgeted_category_without_spending_is_listed(self) -> None:
        """A budget with no spending anywhere is forecast at 0."""
        result = forecast(HISTORY, D(2026, 5, 10), budgets=[Budget("education", Decimal("50"))])
        assert item(result, "education") == CategoryForecast("education", Decimal("0"), Decimal("0.00"), Decimal("50"))

    def test_category_seen_only_early_in_earlier_months_is_listed(self) -> None:
        """Spending before today's day in earlier months lists the category with nothing more expected."""
        txns = HISTORY + [expense("40", "entertainment", D(2026, 3, 2))]
        assert item(forecast(txns, D(2026, 5, 10)), "entertainment").projected == Decimal("0.00")


class TestHistory:
    def test_one_covered_month_is_not_enough(self) -> None:
        """Data from 1 April covers only April, so nothing is projected."""
        txns = [income("3000", D(2026, 4, 1)), expense("100", "food", D(2026, 5, 2))]
        result = forecast(txns, D(2026, 5, 10))
        assert result.history_months == ((2026, 4),)
        assert not result.enough_data
        assert item(result, "food").projected is None

    def test_data_starting_after_the_first_of_a_month_does_not_cover_it(self) -> None:
        """Data from 2 March covers only April."""
        result = forecast([income("3000", D(2026, 3, 2))], D(2026, 5, 10))
        assert result.history_months == ((2026, 4),)

    def test_two_covered_months_average_over_two(self) -> None:
        """Data from 1 March: (0 + 61) / 2 = 30.50 expected after May 1."""
        result = forecast([income("3000", D(2026, 3, 1)), expense("61", "food", D(2026, 4, 2))], D(2026, 5, 1))
        assert result.enough_data
        assert result.history_months == ((2026, 3), (2026, 4))
        assert item(result, "food").projected == Decimal("30.50")

    def test_leap_february_ignores_days_it_does_not_have(self) -> None:
        """On 28 Feb 2028 only the 29th is left, so 30 January does not count: (90 + 0) / 2 = 45."""
        txns = [income("3000", D(2027, 12, 1)), expense("90", "food", D(2027, 12, 29)),
                expense("90", "food", D(2028, 1, 30))]
        result = forecast(txns, D(2028, 2, 28))
        assert result.days_in_month == 29
        assert item(result, "food").projected == Decimal("45.00")

    def test_year_boundary(self) -> None:
        """On 5 January 2027 the months used are Oct to Dec 2026."""
        result = forecast([income("1", D(2026, 1, 1))], D(2027, 1, 5))
        assert result.history_months == ((2026, 10), (2026, 11), (2026, 12))


class TestWhatCounts:
    def test_income_and_later_dated_expenses_are_left_out(self) -> None:
        """Income, and expenses dated after today, do not count as spent."""
        txns = [expense("70", "food", D(2026, 5, 7)), expense("500", "food", D(2026, 5, 20)),
                income("3000", D(2026, 5, 1))]
        result = forecast(txns, D(2026, 5, 7))
        assert item(result, "food").spent == Decimal("70")
        assert [i.category for i in result.items] == ["food"]

    def test_empty_data(self) -> None:
        """No transactions and no budgets: nothing to forecast."""
        result = forecast([], D(2026, 5, 10))
        assert result.items == [] and result.history_months == () and not result.enough_data

    def test_categories_are_alphabetical(self) -> None:
        """Forecasts are listed by category name."""
        txns = [expense("5", c, D(2026, 5, 1)) for c in ("utilities", "food", "entertainment")]
        assert [i.category for i in forecast(txns, D(2026, 5, 8)).items] == ["entertainment", "food", "utilities"]


class TestProjectedOver:
    @pytest.mark.parametrize("spent, projected, limit, expected", [
        ("100", "477.74", "450", True),    # on course to go over
        ("100", "450.00", "450", False),   # ending exactly at the limit is not over
        ("500", "900.00", "450", False),   # already over: the budget table shows Over
        ("450", "460.00", "450", True),    # at the limit now, over by month end
        ("100", None, "450", False),       # no forecast
        ("100", "900.00", None, False),    # no budget
    ])
    def test_projected_over_rule(self, spent: str, projected: object, limit: object, expected: bool) -> None:
        """Warn only when under or at the limit now and forecast above it."""
        f = CategoryForecast("food", Decimal(spent), None if projected is None else Decimal(str(projected)),
                             None if limit is None else Decimal(str(limit)))
        assert f.projected_over is expected


class TestProperties:
    @settings(max_examples=60, deadline=None)
    @given(
        today=st.dates(min_value=D(2001, 1, 1), max_value=D(2098, 12, 31)),
        amounts=st.lists(st.tuples(st.integers(1, 50000), st.integers(0, 120)), max_size=30),
    )
    def test_forecast_is_never_below_spending(self, today: datetime.date, amounts: List) -> None:
        """Projected is at least what was spent, and equals it on the last day of the month."""
        txns = [expense(str(Decimal(cents) / 100), "food", today - datetime.timedelta(days=back))
                for cents, back in amounts]
        result = forecast(txns, today)
        by_category: Dict[str, CategoryForecast] = {i.category: i for i in result.items}
        for f in by_category.values():
            if f.projected is not None:
                assert f.projected >= f.spent
                if today.day == result.days_in_month:
                    assert f.projected == f.spent
