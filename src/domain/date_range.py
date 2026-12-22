"""DateRange — an optional, inclusive start/end filter (F13)."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional

from src.domain.exceptions import ValidationError


def _is_date(value: object) -> bool:
    return isinstance(value, datetime.date) and not isinstance(value, datetime.datetime)


@dataclass(frozen=True)
class DateRange:
    """Dates from ``start`` to ``end``, both inclusive. Either end may be open (None)."""

    start: Optional[datetime.date] = None
    end: Optional[datetime.date] = None

    def __post_init__(self) -> None:
        for name in ("start", "end"):
            value = getattr(self, name)
            if value is not None and not _is_date(value):
                raise ValidationError(field=name, message="must be a date or None")
        if self.start is not None and self.end is not None and self.start > self.end:
            raise ValidationError(field="date_range", message="start must not be after end")

    def contains(self, day: datetime.date) -> bool:
        """True if ``day`` falls inside the range."""
        if self.start is not None and day < self.start:
            return False
        if self.end is not None and day > self.end:
            return False
        return True

    @property
    def is_unbounded(self) -> bool:
        """True if neither end is set, i.e. the range matches every date."""
        return self.start is None and self.end is None
