"""The fixed list of transaction categories (decision D16)."""

from __future__ import annotations

from typing import Tuple

ALLOWED_CATEGORIES: Tuple[str, ...] = (
    "salary",
    "freelance",
    "food",
    "transportation",
    "housing",
    "utilities",
    "entertainment",
    "healthcare",
    "education",
    "other",
)
