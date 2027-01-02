"""Unit tests for AnomalyDetector (F16)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import List, Optional, Sequence
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.application.anomaly_detector import MIN_EARLIER, MIN_RATIO, AnomalyDetector, UnusualTransaction
from src.domain.date_range import DateRange
from src.domain.transaction import Transaction, TransactionType
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

D = datetime.date


def expense(amount: str, day: datetime.date, category: str = "food", description: str = "x") -> Transaction:
    return Transaction(uuid4(), TransactionType.EXPENSE, Decimal(amount), category, description, day)


def history(*amounts: str, category: str = "food") -> List[Transaction]:
    """Expenses on 1, 2, 3 ... May 2026."""
    return [expense(a, D(2026, 5, i + 1), category) for i, a in enumerate(amounts)]


def unusual(txns: Sequence[Transaction], period: Optional[DateRange] = None) -> List[UnusualTransaction]:
    repo = MagicMock(spec=TransactionRepositoryInterface)
    repo.list_all.return_value = list(txns)
    return AnomalyDetector(repo).unusual(period)


LATER = D(2026, 6, 1)
# Median 14; deviations 4, 2, 0, 2, 4, so the median absolute deviation is 2.
STEADY = history("10", "12", "14", "16", "18")


class TestScore:
    def test_clear_outlier_is_flagged_with_a_reason(self) -> None:
        """60 vs median 14: score 46 / (1.4826 × 2) = 15.5 and 4.3 times the median."""
        [found] = unusual(STEADY + [expense("60", LATER, description="Steakhouse")])
        assert found.transaction.description == "Steakhouse"
        assert found.typical == Decimal("14.00")
        assert found.score == pytest.approx(46 / (1.4826 * 2))
        assert found.reason == "4.3× your typical food expense ($14.00)"

    def test_far_out_but_under_three_times_is_not_flagged(self) -> None:
        """40 scores 8.8 but is only 2.9 times the median."""
        assert unusual(STEADY + [expense("40", LATER)]) == []

    def test_exactly_three_times_is_flagged(self) -> None:
        """42 is exactly 3 times the median of 14."""
        assert [u.transaction.amount for u in unusual(STEADY + [expense("42", LATER)])] == [Decimal("42")]

    def test_three_times_but_within_a_wide_spread_is_not_flagged(self) -> None:
        """Earlier 10, 10, 30, 50, 50: 90 is 3 times the median but scores only 60 / (1.4826 × 20) = 2.0."""
        wide = history("10", "10", "30", "50", "50")
        assert unusual(wide + [expense("90", LATER)]) == []
        [found] = unusual(wide + [expense("150", LATER)])
        assert found.score == pytest.approx(120 / (1.4826 * 20))

    def test_small_and_ordinary_expenses_are_never_flagged(self) -> None:
        """Amounts at or below the usual amount are not unusual."""
        assert unusual(STEADY + [expense("1", LATER), expense("14", D(2026, 6, 2))]) == []


class TestNoSpread:
    def test_mostly_identical_amounts_use_the_mean_deviation(self) -> None:
        """Earlier 10, 10, 10, 40, 50: MAD is 0, mean deviation 14; 30 scores 1.1, 100 scores 5.1."""
        base = history("10", "10", "10", "40", "50")
        assert unusual(base + [expense("30", LATER)]) == []
        [found] = unusual(base + [expense("100", LATER)])
        assert found.score == pytest.approx(90 / (1.2533 * 14))

    def test_all_identical_amounts_use_the_ratio_alone(self) -> None:
        """Five payments of 25: 74.99 is under 3 times, 75.00 is not."""
        same = history("25", "25", "25", "25", "25")
        assert unusual(same + [expense("74.99", LATER)]) == []
        assert len(unusual(same + [expense("75.00", LATER)])) == 1


class TestHistory:
    def test_needs_five_earlier_expenses(self) -> None:
        """With 4 earlier expenses nothing is flagged."""
        assert unusual(STEADY[:4] + [expense("500", LATER)]) == []

    def test_same_day_expenses_are_not_earlier(self) -> None:
        """An expense on the same day does not count as history."""
        txns = STEADY[:4] + [expense("14", LATER), expense("500", LATER)]
        assert unusual(txns) == []

    def test_categories_are_compared_separately(self) -> None:
        """A 60 transport expense is not compared with food history."""
        assert unusual(STEADY + [expense("60", LATER, "transportation")]) == []

    def test_income_is_ignored(self) -> None:
        """Income is never flagged and is not history."""
        pay = [Transaction(uuid4(), TransactionType.INCOME, Decimal("10"), "salary", "x", D(2026, 5, i)) for i in range(1, 7)]
        big = Transaction(uuid4(), TransactionType.INCOME, Decimal("9000"), "salary", "x", LATER)
        assert unusual(pay + [big]) == []

    def test_empty(self) -> None:
        """No transactions, nothing flagged."""
        assert unusual([]) == []


class TestPeriodAndOrder:
    def test_period_limits_what_is_listed_but_not_the_history(self) -> None:
        """History before the period still counts; only expenses inside it are listed."""
        txns = STEADY + [expense("60", D(2026, 6, 1)), expense("70", D(2026, 7, 1))]
        june = DateRange(start=D(2026, 6, 1), end=D(2026, 6, 30))
        assert [u.transaction.amount for u in unusual(txns, june)] == [Decimal("60")]

    def test_newest_first(self) -> None:
        """Flagged expenses are listed newest first."""
        txns = STEADY + [expense("60", D(2026, 6, 1)), expense("70", D(2026, 7, 1))]
        assert [u.transaction.amount for u in unusual(txns)] == [Decimal("70"), Decimal("60")]


class TestProperties:
    @settings(max_examples=80, deadline=None)
    @given(st.lists(st.tuples(st.integers(1, 100000), st.integers(0, 60)), max_size=25))
    def test_every_flag_is_large_and_has_history(self, rows: List) -> None:
        """Anything flagged is at least 3 times its typical amount and has at least 5 earlier expenses."""
        txns = [expense(str(Decimal(c) / 100), D(2026, 1, 1) + datetime.timedelta(days=d)) for c, d in rows]
        for found in unusual(txns):
            assert found.transaction.amount >= Decimal(str(MIN_RATIO)) * found.typical - Decimal("0.01")
            earlier = [t for t in txns if t.date < found.transaction.date]
            assert len(earlier) >= MIN_EARLIER
