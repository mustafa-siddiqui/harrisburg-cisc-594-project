"""AnomalyDetector — flag expenses far above their category's usual amount (F16)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from src.domain.date_range import DateRange
from src.domain.transaction import Transaction, TransactionType
from src.repository.transaction_repository_interface import TransactionRepositoryInterface

MIN_EARLIER = 5
CUTOFF = 3.5
# An expense must also be at least this many times the usual amount, so a
# category of steady small amounts does not flag an ordinary bill.
MIN_RATIO = 3.0
# Scales a median absolute deviation to the standard deviation of a normal
# distribution, so CUTOFF reads as "standard deviations".
MAD_TO_SD = 1.4826
# When at least half the earlier amounts are identical the MAD is 0; the
# mean absolute deviation, scaled the same way, is used instead.
MEAN_AD_TO_SD = 1.2533


@dataclass(frozen=True)
class UnusualTransaction:
    """A flagged expense, how unusual it is, and the usual amount it was compared with."""

    transaction: Transaction
    score: float
    typical: Decimal

    @property
    def ratio(self) -> float:
        return float(self.transaction.amount / self.typical)

    @property
    def reason(self) -> str:
        return f"{self.ratio:.1f}× your typical {self.transaction.category} expense (${self.typical:,.2f})"


class AnomalyDetector:
    def __init__(self, transactions: TransactionRepositoryInterface) -> None:
        self._transactions = transactions

    def unusual(self, period: Optional[DateRange] = None) -> List[UnusualTransaction]:
        """Expenses in ``period`` (all time if None) that are unusually large; newest first.

        Each expense is compared with the expenses in the same category dated
        before it, and needs at least 5 of them. Its score is how many
        standard deviations it sits above their median, with the spread
        measured robustly (median absolute deviation), so earlier large
        expenses barely move the baseline. It is unusual if the score is
        above 3.5 and the amount is at least 3 times the median. Only
        unusually large expenses are flagged, never small ones.
        """
        by_category: Dict[str, List[Transaction]] = {}
        for txn in self._transactions.list_all():
            if txn.type is TransactionType.EXPENSE:
                by_category.setdefault(txn.category, []).append(txn)

        flagged: List[UnusualTransaction] = []
        for txns in by_category.values():
            txns.sort(key=lambda t: t.date)
            for txn in txns:
                if period is not None and not period.contains(txn.date):
                    continue
                earlier = [float(t.amount) for t in txns if t.date < txn.date]
                if len(earlier) < MIN_EARLIER:
                    continue
                result = _score(float(txn.amount), earlier)
                if result is None:
                    continue
                score, median = result
                if score > CUTOFF and float(txn.amount) >= MIN_RATIO * median:
                    typical = Decimal(str(median)).quantize(Decimal("0.01"))
                    flagged.append(UnusualTransaction(txn, score, typical))
        flagged.sort(key=lambda u: (u.transaction.date, u.transaction.amount), reverse=True)
        return flagged


def _score(amount: float, earlier: List[float]) -> Optional[Tuple[float, float]]:
    """(score, median) for ``amount`` against ``earlier``; None if it is not above a positive median."""
    median = statistics.median(earlier)
    if median <= 0 or amount <= median:
        return None
    mad = statistics.median(abs(x - median) for x in earlier)
    if mad > 0:
        return (amount - median) / (MAD_TO_SD * mad), median
    mean_ad = statistics.fmean(abs(x - median) for x in earlier)
    if mean_ad > 0:
        return (amount - median) / (MEAN_AD_TO_SD * mean_ad), median
    # Every earlier amount is identical: any larger amount is infinitely far
    # out, and MIN_RATIO alone decides.
    return float("inf"), median
