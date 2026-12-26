"""Unit and property tests for the recurring schedule (F11)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.domain.recurring_rule import Frequency, RecurringRule, nth_occurrence, occurrences
from src.domain.transaction import TransactionType

D = datetime.date


def rule(start: datetime.date, frequency=Frequency.MONTHLY, end=None) -> RecurringRule:
    return RecurringRule(
        id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal("10.00"), category="housing",
        description="Rent", frequency=frequency, start_date=start, end_date=end,
    )


class TestMonthly:
    def test_same_day_each_month(self) -> None:
        assert occurrences(rule(D(2026, 1, 15)), None, D(2026, 4, 30)) == [
            D(2026, 1, 15), D(2026, 2, 15), D(2026, 3, 15), D(2026, 4, 15)]

    def test_jan_31_in_a_leap_year_uses_feb_29_then_returns_to_31(self) -> None:
        assert occurrences(rule(D(2028, 1, 31)), None, D(2028, 5, 31)) == [
            D(2028, 1, 31), D(2028, 2, 29), D(2028, 3, 31), D(2028, 4, 30), D(2028, 5, 31)]

    def test_jan_31_in_a_common_year_uses_feb_28(self) -> None:
        assert occurrences(rule(D(2027, 1, 31)), None, D(2027, 3, 31))[1] == D(2027, 2, 28)

    @pytest.mark.parametrize(
        "day, feb_2027, feb_2028",
        [(28, 28, 28), (29, 28, 29), (30, 28, 29), (31, 28, 29)],
    )
    def test_days_28_to_31_in_february(self, day, feb_2027, feb_2028) -> None:
        dates = occurrences(rule(D(2027, 1, day)), None, D(2028, 3, 1))
        assert D(2027, 2, feb_2027) in dates and D(2028, 2, feb_2028) in dates

    def test_day_30_in_months_with_30_and_31_days(self) -> None:
        assert occurrences(rule(D(2026, 3, 30)), None, D(2026, 6, 30)) == [
            D(2026, 3, 30), D(2026, 4, 30), D(2026, 5, 30), D(2026, 6, 30)]

    def test_year_end(self) -> None:
        assert occurrences(rule(D(2026, 11, 30)), None, D(2027, 2, 28)) == [
            D(2026, 11, 30), D(2026, 12, 30), D(2027, 1, 30), D(2027, 2, 28)]

    def test_nth_occurrence_counts_from_the_start(self) -> None:
        r = rule(D(2028, 1, 31))
        assert [nth_occurrence(r, n) for n in (0, 1, 2, 13)] == [D(2028, 1, 31), D(2028, 2, 29), D(2028, 3, 31), D(2029, 2, 28)]
        with pytest.raises(ValueError):
            nth_occurrence(r, -1)


class TestWeekly:
    def test_same_weekday(self) -> None:
        dates = occurrences(rule(D(2026, 12, 18), Frequency.WEEKLY), None, D(2027, 1, 8))
        assert dates == [D(2026, 12, 18), D(2026, 12, 25), D(2027, 1, 1), D(2027, 1, 8)]
        assert {d.weekday() for d in dates} == {4}

    def test_across_feb_29(self) -> None:
        assert occurrences(rule(D(2028, 2, 22), Frequency.WEEKLY), None, D(2028, 3, 7)) == [
            D(2028, 2, 22), D(2028, 2, 29), D(2028, 3, 7)]


class TestWindow:
    def test_start_date_itself_is_included(self) -> None:
        assert occurrences(rule(D(2026, 5, 15)), None, D(2026, 5, 15)) == [D(2026, 5, 15)]

    def test_until_before_start_gives_nothing(self) -> None:
        assert occurrences(rule(D(2026, 5, 15)), None, D(2026, 5, 14)) == []

    def test_after_is_exclusive(self) -> None:
        r = rule(D(2026, 1, 10))
        assert occurrences(r, D(2026, 3, 10), D(2026, 5, 31)) == [D(2026, 4, 10), D(2026, 5, 10)]
        assert occurrences(r, D(2026, 3, 9), D(2026, 3, 31)) == [D(2026, 3, 10)]

    def test_after_before_start_is_like_none(self) -> None:
        r = rule(D(2026, 1, 10))
        assert occurrences(r, D(2025, 6, 1), D(2026, 2, 28)) == occurrences(r, None, D(2026, 2, 28))

    @pytest.mark.parametrize(
        "end, expected_last",
        [(D(2026, 3, 10), D(2026, 3, 10)), (D(2026, 3, 9), D(2026, 2, 10)), (D(2026, 3, 11), D(2026, 3, 10))],
        ids=["on-occurrence", "day-before", "day-after"],
    )
    def test_end_date_is_inclusive(self, end, expected_last) -> None:
        dates = occurrences(rule(D(2026, 1, 10), end=end), None, D(2026, 12, 31))
        assert dates[-1] == expected_last

    def test_end_date_on_start_date(self) -> None:
        assert occurrences(rule(D(2026, 1, 10), end=D(2026, 1, 10)), None, D(2027, 1, 1)) == [D(2026, 1, 10)]

    def test_stops_before_year_10000(self) -> None:
        dates = occurrences(rule(D(9999, 10, 31)), None, D(9999, 12, 31))
        assert dates == [D(9999, 10, 31), D(9999, 11, 30), D(9999, 12, 31)]
        assert occurrences(rule(D(9999, 12, 24), Frequency.WEEKLY), D(9999, 12, 24), D.max) == [D(9999, 12, 31)]

    def test_long_gap_catches_up_every_date(self) -> None:
        # 2,191 days = 313 full weeks after the start date, plus the start date itself.
        assert len(occurrences(rule(D(2020, 1, 1), Frequency.WEEKLY), None, D(2025, 12, 31))) == 314
        assert len(occurrences(rule(D(2020, 1, 31)), None, D(2025, 12, 31))) == 72


# --- Properties --------------------------------------------------------------

dates = st.dates(min_value=D(2000, 1, 1), max_value=D(2060, 12, 31))
frequencies = st.sampled_from(list(Frequency))


@st.composite
def rules(draw):
    start = draw(dates)
    end = draw(st.none() | st.dates(min_value=start, max_value=D(2061, 12, 31)))
    return rule(start, draw(frequencies), end)


@settings(max_examples=200)
@given(r=rules(), after=st.none() | dates, until=dates)
def test_dates_are_unique_ordered_and_in_range(r, after, until) -> None:
    result = occurrences(r, after, until)
    assert result == sorted(set(result))
    for day in result:
        assert day >= r.start_date and day <= until
        assert after is None or day > after
        assert r.end_date is None or day <= r.end_date


@settings(max_examples=200)
@given(r=rules(), a=dates, b=dates)
def test_splitting_the_period_gives_the_same_dates(r, a, b) -> None:
    middle, until = sorted((a, b))
    whole = occurrences(r, None, until)
    assert occurrences(r, None, middle) + occurrences(r, middle, until) == whole


@settings(max_examples=200)
@given(r=rules(), until=dates)
def test_schedule_keeps_the_day_or_weekday(r, until) -> None:
    for day in occurrences(r, None, until):
        if r.frequency is Frequency.WEEKLY:
            assert day.weekday() == r.start_date.weekday()
        else:
            assert day.day == r.start_date.day or (day.day < r.start_date.day and (day + datetime.timedelta(days=1)).day == 1)


@settings(max_examples=200)
@given(r=rules(), after=dates, until=dates)
def test_skipping_ahead_matches_filtering_from_the_start(r, after, until) -> None:
    assert occurrences(r, after, until) == [d for d in occurrences(r, None, until) if d > after]
