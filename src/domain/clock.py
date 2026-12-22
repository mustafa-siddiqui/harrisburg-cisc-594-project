"""Clock — the only source of "today" in the application.

Code that needs the current date receives a Clock instead of calling
``datetime.date.today()`` directly, so tests can pin the date with
FixedClock (risk R4).
"""

from __future__ import annotations

import datetime
from abc import ABC, abstractmethod


class Clock(ABC):
    """Supplies the current date."""

    @abstractmethod
    def today(self) -> datetime.date:
        """Return the current date."""


class SystemClock(Clock):
    """The real clock, used when the application runs."""

    def today(self) -> datetime.date:
        return datetime.date.today()


class FixedClock(Clock):
    """A clock that returns a set date until told otherwise. For tests."""

    def __init__(self, today: datetime.date) -> None:
        self.set_today(today)

    def today(self) -> datetime.date:
        return self._today

    def set_today(self, today: datetime.date) -> None:
        if not isinstance(today, datetime.date) or isinstance(today, datetime.datetime):
            raise TypeError("today must be a datetime.date")
        self._today = today
