"""Tests for the synthetic demo data generator."""

from __future__ import annotations

import datetime
import statistics
from decimal import Decimal
from typing import Dict, List, Set, Tuple

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.application.demo_data import (
    MIN_EARLIER_FOR_PLANT,
    PLANT_FACTOR_RANGE,
    PLANTABLE_CATEGORIES,
    DemoData,
    generate,
)
from src.domain.categories import ALLOWED_CATEGORIES
from src.domain.transaction import Transaction, TransactionType
from src.domain.validator import Validator

END = datetime.date(2026, 5, 15)


def fingerprint(data: DemoData) -> List[Tuple[str, str, str, str, str, str]]:
    return [(str(t.id), t.type.value, str(t.amount), t.category, t.description, t.date.isoformat())
            for t in data.transactions]


def months_of(data: DemoData) -> Set[Tuple[int, int]]:
    return {(t.date.year, t.date.month) for t in data.transactions}


class TestDeterminism:
    def test_same_seed_gives_identical_data(self) -> None:
        """Two runs with one seed produce the same transactions and planted ids."""
        first: DemoData = generate(42, END)
        second: DemoData = generate(42, END)
        assert fingerprint(first) == fingerprint(second)
        assert first.unusual_ids == second.unusual_ids

    def test_different_seeds_give_different_data(self) -> None:
        """A new seed changes the amounts, dates and descriptions."""
        assert fingerprint(generate(1, END)) != fingerprint(generate(2, END))

    def test_seed_is_reported(self) -> None:
        """The seed is returned so a demo can be reproduced."""
        assert generate(7, END).seed == 7


class TestShape:
    def test_covers_the_requested_months_and_stops_at_end(self) -> None:
        """Six months means December through May, with nothing after the end date."""
        data: DemoData = generate(3, END, months=6)
        assert months_of(data) == {(2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5)}
        assert max(t.date for t in data.transactions) <= END
        assert min(t.date for t in data.transactions) >= datetime.date(2025, 12, 1)

    def test_one_month(self) -> None:
        """A single month covers only the end date's month."""
        assert months_of(generate(3, END, months=1)) == {(2026, 5)}

    def test_months_must_be_positive(self) -> None:
        """Zero months is rejected."""
        with pytest.raises(ValueError):
            generate(3, END, months=0)

    def test_every_month_has_a_paycheck_and_rent(self) -> None:
        """Salary and rent appear once on the first of every month."""
        data: DemoData = generate(5, END)
        for category in ("salary", "housing"):
            firsts: List[datetime.date] = [t.date for t in data.transactions if t.category == category]
            assert sorted(firsts) == [datetime.date(y, m, 1) for y, m in sorted(months_of(data))]

    def test_sorted_by_date(self) -> None:
        """Transactions come oldest first."""
        dates: List[datetime.date] = [t.date for t in generate(9, END).transactions]
        assert dates == sorted(dates)

    def test_descriptions_vary(self) -> None:
        """Merchant names show store numbers and different casing, like real statements."""
        descriptions: List[str] = [t.description for t in generate(11, END).transactions]
        assert any("#" in d for d in descriptions)
        assert any(d.isupper() for d in descriptions)


class TestValidity:
    @settings(max_examples=40, deadline=None)
    @given(seed=st.integers(min_value=0, max_value=2**32), months=st.integers(min_value=1, max_value=12),
           end=st.dates(min_value=datetime.date(2001, 1, 1), max_value=datetime.date(2098, 12, 31)))
    def test_every_transaction_passes_the_app_validator(self, seed: int, months: int, end: datetime.date) -> None:
        """Any seed, length and end date gives data the app itself would accept."""
        data: DemoData = generate(seed, end, months)
        validator: Validator = Validator()
        ids: Set[str] = set()
        for t in data.transactions:
            assert t.category in ALLOWED_CATEGORIES
            assert validator.validate_amount(str(t.amount)) == t.amount
            assert t.amount.as_tuple().exponent == -2
            assert validator.validate_description(t.description) == t.description
            assert t.date <= end
            ids.add(str(t.id))
        assert len(ids) == len(data.transactions)
        assert data.unusual_ids <= {t.id for t in data.transactions}


class TestPlantedUnusualExpenses:
    @pytest.mark.parametrize("seed", range(20))
    def test_planted_expenses_are_well_above_their_category(self, seed: int) -> None:
        """Each planted expense has enough earlier history and is several times its category's median."""
        data: DemoData = generate(seed, END)
        by_id: Dict[object, Transaction] = {t.id: t for t in data.transactions}
        assert data.unusual_ids, "at least one expense is planted"
        for planted_id in data.unusual_ids:
            planted: Transaction = by_id[planted_id]
            assert planted.type is TransactionType.EXPENSE
            assert planted.category in PLANTABLE_CATEGORIES
            earlier: List[Decimal] = [
                t.amount for t in data.transactions
                if t.category == planted.category and t.type is TransactionType.EXPENSE
                and t.date < planted.date and t.id not in data.unusual_ids
            ]
            assert len(earlier) >= MIN_EARLIER_FOR_PLANT
            assert planted.amount >= statistics.median(earlier) * Decimal(str(PLANT_FACTOR_RANGE[0])) * Decimal("0.99")

    def test_nothing_is_planted_in_the_first_month(self) -> None:
        """The first month has no earlier history, so nothing unusual is planted there."""
        data: DemoData = generate(4, END)
        first_month: Tuple[int, int] = min(months_of(data))
        assert all((t.date.year, t.date.month) != first_month
                   for t in data.transactions if t.id in data.unusual_ids)

    def test_one_month_plants_nothing(self) -> None:
        """With a single month there is no earlier history to compare against."""
        assert generate(4, END, months=1).unusual_ids == frozenset()
