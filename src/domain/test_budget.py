"""Unit and property tests for the budget status rule (F10, D12)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from src.domain.budget import BudgetReport, BudgetStatus, budget_status

D = Decimal


@pytest.mark.parametrize(
    "spent, expected",
    [
        ("0", BudgetStatus.ON_TRACK),
        ("79.99", BudgetStatus.ON_TRACK),
        ("80.00", BudgetStatus.WARNING),
        ("99.99", BudgetStatus.WARNING),
        ("100.00", BudgetStatus.WARNING),
        ("100.01", BudgetStatus.OVER),
        ("5000", BudgetStatus.OVER),
    ],
)
def test_boundaries_for_a_100_dollar_limit(spent: str, expected: BudgetStatus) -> None:
    assert budget_status(D(spent), D("100.00")) is expected


def test_exact_comparison_not_rounded_percentage() -> None:
    # 79.93% must stay On Track, although a percentage rounded to a whole number would read 80%.
    assert budget_status(D("2.39"), D("2.99")) is BudgetStatus.ON_TRACK  # 79.93%
    assert budget_status(D("2.40"), D("3.00")) is BudgetStatus.WARNING  # exactly 80%


def test_smallest_limit() -> None:
    assert budget_status(D("0.00"), D("0.01")) is BudgetStatus.ON_TRACK
    assert budget_status(D("0.01"), D("0.01")) is BudgetStatus.WARNING
    assert budget_status(D("0.02"), D("0.01")) is BudgetStatus.OVER


def test_no_limit_means_no_budget() -> None:
    assert budget_status(D("10"), None) is BudgetStatus.NO_BUDGET


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_non_positive_limit_is_rejected(limit: str) -> None:
    with pytest.raises(ValueError):
        budget_status(D("1"), D(limit))


def test_labels() -> None:
    assert [s.value for s in BudgetStatus] == ["On Track", "Warning", "Over", "No budget"]


def test_no_budget_has_no_severity() -> None:
    with pytest.raises(KeyError):
        BudgetStatus.NO_BUDGET.severity


def test_report_remaining() -> None:
    over = BudgetReport("food", 2026, 5, D("100"), D("120.50"), BudgetStatus.OVER)
    assert over.remaining == D("-20.50")
    unbudgeted = BudgetReport("food", 2026, 5, None, D("5"), BudgetStatus.NO_BUDGET)
    assert unbudgeted.remaining is None


# --- Properties --------------------------------------------------------------

cents = st.integers(min_value=0, max_value=10**14).map(lambda c: D(c) / 100)
positive_cents = st.integers(min_value=1, max_value=10**14).map(lambda c: D(c) / 100)


@given(limit=positive_cents, a=cents, b=cents)
def test_more_spending_never_improves_status(limit: Decimal, a: Decimal, b: Decimal) -> None:
    low, high = sorted((a, b))
    assert budget_status(low, limit).severity <= budget_status(high, limit).severity


@given(limit=positive_cents, spent=cents)
def test_status_matches_the_definition(limit: Decimal, spent: Decimal) -> None:
    # Integer cross-multiplication: spent/limit compared with 4/5 and 1, no rounding.
    s, lim = int(spent * 100), int(limit * 100)
    expected = (
        BudgetStatus.OVER if s > lim
        else BudgetStatus.WARNING if 5 * s >= 4 * lim
        else BudgetStatus.ON_TRACK
    )
    assert budget_status(spent, limit) is expected
