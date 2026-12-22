"""Unit tests for DateRange (F13)."""

from __future__ import annotations

import datetime

import pytest

from src.domain.date_range import DateRange
from src.domain.exceptions import ValidationError

D = datetime.date


class TestConstruction:
    def test_defaults_to_unbounded(self) -> None:
        r = DateRange()
        assert r.start is None and r.end is None and r.is_unbounded

    def test_single_day_range_is_valid(self) -> None:
        assert DateRange(D(2026, 5, 1), D(2026, 5, 1)).contains(D(2026, 5, 1))

    def test_start_after_end_is_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc:
            DateRange(D(2026, 5, 2), D(2026, 5, 1))
        assert exc.value.field == "date_range"

    @pytest.mark.parametrize(
        "kwargs, field",
        [
            ({"start": "2026-05-01"}, "start"),
            ({"end": 20260501}, "end"),
            ({"start": datetime.datetime(2026, 5, 1)}, "start"),
        ],
    )
    def test_non_dates_are_rejected(self, kwargs, field) -> None:
        with pytest.raises(ValidationError) as exc:
            DateRange(**kwargs)
        assert exc.value.field == field

    def test_is_immutable(self) -> None:
        r = DateRange(D(2026, 1, 1), D(2026, 1, 31))
        with pytest.raises(AttributeError):
            r.start = D(2025, 1, 1)  # type: ignore[misc]


class TestContains:
    r = DateRange(D(2026, 5, 1), D(2026, 5, 31))

    @pytest.mark.parametrize(
        "day, expected",
        [
            (D(2026, 4, 30), False),  # day before start
            (D(2026, 5, 1), True),  # start is inclusive
            (D(2026, 5, 15), True),
            (D(2026, 5, 31), True),  # end is inclusive
            (D(2026, 6, 1), False),  # day after end
        ],
    )
    def test_bounded_range_boundaries(self, day, expected) -> None:
        assert self.r.contains(day) is expected

    def test_open_start(self) -> None:
        r = DateRange(end=D(2026, 5, 31))
        assert r.contains(D(1900, 1, 1)) and not r.contains(D(2026, 6, 1))
        assert not r.is_unbounded

    def test_open_end(self) -> None:
        r = DateRange(start=D(2026, 5, 1))
        assert r.contains(D(2999, 1, 1)) and not r.contains(D(2026, 4, 30))

    def test_unbounded_contains_everything(self) -> None:
        assert DateRange().contains(D(1, 1, 1)) and DateRange().contains(D(9999, 12, 31))
