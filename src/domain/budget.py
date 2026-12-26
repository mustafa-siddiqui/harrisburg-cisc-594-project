"""Budget — a standing monthly spending limit for one category (F9, D11)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Budget:
    """The limit applies to every month, past and future (D11)."""

    category: str
    monthly_limit: Decimal
