"""Synthetic transaction history for demos and for evaluating the v2 insights.

``generate(seed, end)`` returns several months of realistic income and
expenses ending on ``end``, with a few unusually large expenses planted in
it. The same seed always gives the same data; a new seed gives different
amounts, dates, merchants and planted expenses. The planted expenses are
returned as ground truth, so unusual-transaction detection can be scored.
"""

from __future__ import annotations

import calendar
import datetime
import random
import statistics
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable, Dict, FrozenSet, List, Sequence, Tuple
from uuid import UUID

from src.domain.transaction import Transaction, TransactionType

CENT = Decimal("0.01")

# Categories a planted unusual expense can go in: ones with many ordinary
# expenses each month, so "unusual" is measured against enough history.
PLANTABLE_CATEGORIES: Tuple[str, ...] = ("food", "transportation", "entertainment", "other")
MIN_EARLIER_FOR_PLANT = 5
PLANT_FACTOR_RANGE: Tuple[float, float] = (4.0, 8.0)

GROCERS: Tuple[str, ...] = ("Trader Joe's", "Whole Foods Market", "Safeway", "Aldi", "Giant Food", "Wegmans")
RESTAURANTS: Tuple[str, ...] = ("Chipotle", "Panera Bread", "Thai Orchid", "Sushi Zen", "Joe's Pizza", "Starbucks")
RIDES: Tuple[str, ...] = ("Uber trip", "Lyft ride")
FUEL: Tuple[str, ...] = ("Shell", "Sunoco", "Exxon", "Sheetz")
FUN: Tuple[str, ...] = ("AMC Theatres", "Steam purchase", "Bowling alley", "Concert tickets", "Barnes & Noble")
MISC: Tuple[str, ...] = ("Amazon order", "Target", "CVS", "Post office", "Hardware store", "Gift")
CARE: Tuple[str, ...] = ("Pharmacy copay", "Doctor visit copay", "Dentist copay")
LEARNING: Tuple[str, ...] = ("Online course", "Textbook", "Workshop fee")


@dataclass(frozen=True)
class DemoData:
    """A generated history and which of its expenses were planted as unusual."""

    seed: int
    transactions: List[Transaction]
    unusual_ids: FrozenSet[UUID]


def generate(seed: int, end: datetime.date, months: int = 6) -> DemoData:
    """History from the first day of the month ``months - 1`` before ``end``'s, through ``end``."""
    if months < 1:
        raise ValueError("months must be at least 1")
    rng: random.Random = random.Random(seed)
    builder: _Builder = _Builder(rng, end)
    profile: _Profile = _Profile.draw(rng)
    month_starts: List[datetime.date] = _month_starts(end, months)
    for start in month_starts:
        _add_month(builder, profile, start)
    builder.transactions.sort(key=lambda t: (t.date, str(t.id)))
    unusual: FrozenSet[UUID] = _plant_unusual(builder, month_starts)
    builder.transactions.sort(key=lambda t: (t.date, str(t.id)))
    return DemoData(seed=seed, transactions=builder.transactions, unusual_ids=unusual)


@dataclass(frozen=True)
class _Profile:
    """The steady parts of one person's finances, drawn once per dataset."""

    salary: float
    rent: float
    internet: float
    phone: float
    streaming: float
    transit_pass: float

    @classmethod
    def draw(cls, rng: random.Random) -> "_Profile":
        return cls(
            salary=rng.uniform(3600, 5200),
            rent=rng.uniform(1100, 1800),
            internet=rng.uniform(45, 85),
            phone=rng.uniform(30, 65),
            streaming=rng.choice([9.99, 12.99, 15.49, 17.99]),
            transit_pass=rng.uniform(60, 110),
        )


class _Builder:
    def __init__(self, rng: random.Random, end: datetime.date) -> None:
        self.rng: random.Random = rng
        self.end: datetime.date = end
        self.transactions: List[Transaction] = []

    def add(self, kind: TransactionType, amount: float, category: str, description: str,
            day: datetime.date) -> None:
        """Add a transaction unless it falls after ``end``."""
        if day > self.end:
            return
        self.transactions.append(Transaction(
            id=UUID(int=self.rng.getrandbits(128), version=4),
            type=kind,
            amount=_money(amount),
            category=category,
            description=description,
            date=day,
        ))


def _add_month(b: _Builder, p: _Profile, start: datetime.date) -> None:
    rng: random.Random = b.rng
    days: int = calendar.monthrange(start.year, start.month)[1]

    def day(low: int = 1, high: int = days) -> datetime.date:
        return start.replace(day=rng.randint(low, min(high, days)))

    def around(value: float, spread: float) -> float:
        return value * rng.uniform(1 - spread, 1 + spread)

    income, expense = TransactionType.INCOME, TransactionType.EXPENSE
    b.add(income, around(p.salary, 0.02), "salary", "Paycheck", start.replace(day=1))
    for _ in range(rng.choice([0, 0, 1, 1, 2])):
        b.add(income, rng.uniform(150, 900), "freelance", _vary(rng, "Freelance project"), day())
    b.add(expense, p.rent, "housing", "Rent", start.replace(day=1))
    b.add(expense, rng.uniform(55, 150), "utilities", _vary(rng, "Electric bill"), day(8, 16))
    b.add(expense, p.internet, "utilities", "Internet", day(18, 22))
    b.add(expense, p.phone, "utilities", "Phone bill", day(23, 27))
    for _ in range(rng.randint(5, 9)):
        b.add(expense, rng.uniform(35, 140), "food", _store(rng, rng.choice(GROCERS)), day())
    for _ in range(rng.randint(4, 10)):
        b.add(expense, rng.uniform(9, 55), "food", _store(rng, rng.choice(RESTAURANTS)), day())
    b.add(expense, p.transit_pass, "transportation", "Transit pass", day(1, 3))
    for _ in range(rng.randint(2, 4)):
        b.add(expense, rng.uniform(30, 65), "transportation", _store(rng, rng.choice(FUEL)), day())
    for _ in range(rng.randint(0, 4)):
        b.add(expense, rng.uniform(8, 32), "transportation", _vary(rng, rng.choice(RIDES)), day())
    b.add(expense, p.streaming, "entertainment", "Streaming subscription", day(5, 7))
    for _ in range(rng.randint(2, 5)):
        b.add(expense, rng.uniform(10, 80), "entertainment", _vary(rng, rng.choice(FUN)), day())
    for _ in range(rng.randint(0, 2)):
        b.add(expense, rng.uniform(20, 150), "healthcare", _vary(rng, rng.choice(CARE)), day())
    for _ in range(rng.choice([0, 0, 0, 1])):
        b.add(expense, rng.uniform(15, 200), "education", _vary(rng, rng.choice(LEARNING)), day())
    for _ in range(rng.randint(2, 4)):
        b.add(expense, rng.uniform(5, 100), "other", _vary(rng, rng.choice(MISC)), day())


def _plant_unusual(b: _Builder, month_starts: Sequence[datetime.date]) -> FrozenSet[UUID]:
    """Add a few expenses several times a category's typical amount; return their ids."""
    rng: random.Random = b.rng
    planted: List[UUID] = []
    target: int = rng.randint(1, 2) * len(month_starts) // 2 or 1
    candidates: List[Tuple[str, datetime.date]] = [
        (category, start.replace(day=rng.randint(2, calendar.monthrange(start.year, start.month)[1])))
        for start in month_starts[1:]
        for category in PLANTABLE_CATEGORIES
    ]
    rng.shuffle(candidates)
    describe: Dict[str, Callable[[], str]] = {
        "food": lambda: _store(rng, rng.choice(RESTAURANTS)),
        "transportation": lambda: _vary(rng, rng.choice(RIDES + ("Car repair", "Airport shuttle"))),
        "entertainment": lambda: _vary(rng, rng.choice(FUN)),
        "other": lambda: _vary(rng, rng.choice(MISC)),
    }
    for category, when in candidates:
        if len(planted) >= target or when > b.end:
            continue
        earlier: List[Decimal] = [
            t.amount for t in b.transactions
            if t.category == category and t.type is TransactionType.EXPENSE and t.date < when
        ]
        if len(earlier) < MIN_EARLIER_FOR_PLANT:
            continue
        typical: float = float(statistics.median(earlier))
        before: int = len(b.transactions)
        b.add(TransactionType.EXPENSE, typical * rng.uniform(*PLANT_FACTOR_RANGE), category, describe[category](), when)
        if len(b.transactions) > before:
            planted.append(b.transactions[-1].id)
    return frozenset(planted)


def _month_starts(end: datetime.date, months: int) -> List[datetime.date]:
    starts: List[datetime.date] = []
    year, month = end.year, end.month
    for _ in range(months):
        starts.append(datetime.date(year, month, 1))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return starts[::-1]


def _money(value: float) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _store(rng: random.Random, name: str) -> str:
    """A merchant name as a bank statement might show it: sometimes with a store number."""
    return _vary(rng, f"{name} #{rng.randint(100, 9999)}" if rng.random() < 0.4 else name)


def _vary(rng: random.Random, text: str) -> str:
    """Occasionally change the casing, as real statements do."""
    roll: float = rng.random()
    if roll < 0.15:
        return text.upper()
    if roll < 0.25:
        return text.lower()
    return text
