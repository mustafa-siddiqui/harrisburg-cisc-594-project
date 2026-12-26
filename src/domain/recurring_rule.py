"""Recurring rules and their schedule (F11).

``occurrences()`` is a pure function: it reads no clock and no files, so the
schedule can be tested on its own (including with Hypothesis).
"""

from __future__ import annotations

import calendar
import datetime
import enum
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from src.domain.transaction import TransactionType


class Frequency(enum.Enum):
    MONTHLY = "monthly"
    WEEKLY = "weekly"


@dataclass(frozen=True)
class RecurringRule:
    """A transaction that repeats monthly or weekly from ``start_date``.

    The start date sets the schedule: the same day of the month (the last
    day in shorter months) or the same weekday. ``end_date`` is inclusive.
    ``last_generated_date`` is the latest occurrence already turned into a
    transaction; it is what stops a deleted transaction from coming back.
    A rule with ``cancelled_on`` set creates nothing more (D15).
    """

    id: UUID
    type: TransactionType
    amount: Decimal
    category: str
    description: str
    frequency: Frequency
    start_date: datetime.date
    end_date: Optional[datetime.date] = None
    cancelled_on: Optional[datetime.date] = None
    last_generated_date: Optional[datetime.date] = None

    @property
    def is_cancelled(self) -> bool:
        return self.cancelled_on is not None

    def with_last_generated(self, day: datetime.date) -> "RecurringRule":
        return replace(self, last_generated_date=day)

    def cancelled(self, day: datetime.date) -> "RecurringRule":
        return replace(self, cancelled_on=day)


def nth_occurrence(rule: RecurringRule, n: int) -> datetime.date:
    """The n-th scheduled date (n = 0 is the start date).

    Monthly dates are always worked out from the start date, never from the
    previous occurrence, so Jan 31 gives Feb 28/29 and then Mar 31.
    """
    if n < 0:
        raise ValueError("n must not be negative")
    start = rule.start_date
    if rule.frequency is Frequency.WEEKLY:
        return start + datetime.timedelta(weeks=n)
    months = start.month - 1 + n
    year, month = start.year + months // 12, months % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def occurrences(
    rule: RecurringRule,
    after: Optional[datetime.date],
    until: datetime.date,
) -> List[datetime.date]:
    """Scheduled dates later than ``after`` and no later than ``until``.

    ``after`` = None means "from the start date". Dates past the rule's end
    date are never returned. Cancellation is not considered here; the
    service decides what a cancelled rule may create.
    """
    last = until if rule.end_date is None else min(until, rule.end_date)
    dates: List[datetime.date] = []
    n = _first_index_after(rule, after)
    while True:
        try:
            day = nth_occurrence(rule, n)
        except (OverflowError, ValueError):  # beyond year 9999
            break
        if day > last:
            break
        dates.append(day)
        n += 1
    return dates


def next_occurrence(rule: RecurringRule, after: datetime.date) -> Optional[datetime.date]:
    """The first scheduled date later than ``after``, or None if the rule has ended."""
    try:
        day = nth_occurrence(rule, _first_index_after(rule, after))
    except (OverflowError, ValueError):  # beyond year 9999
        return None
    if rule.end_date is not None and day > rule.end_date:
        return None
    return day


def describe_schedule(rule: RecurringRule) -> str:
    """'Monthly on day 31' or 'Weekly on Friday'."""
    if rule.frequency is Frequency.WEEKLY:
        return f"Weekly on {rule.start_date:%A}"
    return f"Monthly on day {rule.start_date.day}"


def _first_index_after(rule: RecurringRule, after: Optional[datetime.date]) -> int:
    """Smallest n whose occurrence is later than ``after`` (skips the past quickly)."""
    if after is None or after < rule.start_date:
        return 0
    if rule.frequency is Frequency.WEEKLY:
        n = (after - rule.start_date).days // 7
    else:
        n = (after.year - rule.start_date.year) * 12 + (after.month - rule.start_date.month)
    n = max(n - 1, 0)
    while nth_occurrence(rule, n) <= after:
        n += 1
    return n
