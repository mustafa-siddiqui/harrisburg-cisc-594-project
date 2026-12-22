"""Unit tests for Clock, SystemClock and FixedClock."""

from __future__ import annotations

import datetime

import pytest

from src.domain.clock import Clock, FixedClock, SystemClock


def test_clock_is_abstract() -> None:
    with pytest.raises(TypeError):
        Clock()  # type: ignore[abstract]


def test_system_clock_returns_todays_date() -> None:
    before = datetime.date.today()
    result = SystemClock().today()
    after = datetime.date.today()
    assert before <= result <= after
    assert type(result) is datetime.date


def test_fixed_clock_returns_the_set_date_and_can_move() -> None:
    clock = FixedClock(datetime.date(2028, 2, 29))
    assert clock.today() == datetime.date(2028, 2, 29)
    clock.set_today(datetime.date(2028, 3, 1))
    assert clock.today() == datetime.date(2028, 3, 1)


@pytest.mark.parametrize("bad", ["2028-02-29", None, datetime.datetime(2028, 2, 29, 12, 0)])
def test_fixed_clock_rejects_non_dates(bad) -> None:
    with pytest.raises(TypeError):
        FixedClock(bad)
