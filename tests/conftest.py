"""Shared fixtures for integration and system (UI) tests."""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Dict, List

import pytest
from streamlit.testing.v1 import AppTest

from src.application.ledger import Ledger
from src.domain.clock import FixedClock
from src.domain.validator import Validator
from src.repository.json_transaction_repository import JsonTransactionRepository
from src.ui import services

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_FILE = str(PROJECT_ROOT / "streamlit_app.py")
PAGES = {
    "dashboard": "src/ui/views/dashboard.py",
    "transactions": "src/ui/views/transactions.py",
    "budgets": "src/ui/views/budgets.py",
    "recurring": "src/ui/views/recurring.py",
}
# The first AppTest run imports pandas and altair, which can exceed the
# default 3-second timeout (found in the v1 planning prototype).
APP_TIMEOUT = 30

DEFAULT_TODAY = datetime.date(2026, 5, 15)


class UiHarness:
    """Runs the real Streamlit app against a temporary data folder on a fixed date."""

    def __init__(self, data_dir: Path, clock: FixedClock) -> None:
        self.data_dir = data_dir
        self.clock = clock

    @property
    def transactions_file(self) -> Path:
        return self.data_dir / services.TRANSACTIONS_FILE

    @property
    def budgets_file(self) -> Path:
        return self.data_dir / services.BUDGETS_FILE

    @property
    def rules_file(self) -> Path:
        return self.data_dir / services.RECURRING_RULES_FILE

    def open(self, page: str = "dashboard") -> AppTest:
        """Start a fresh app session (like opening the app) on the given page."""
        at = AppTest.from_file(APP_FILE, default_timeout=APP_TIMEOUT).run()
        if page != "dashboard":
            at.switch_page(PAGES[page]).run()
        return at

    def seed(self, *rows: Dict[str, str]) -> List:
        """Record transactions directly through the Ledger, bypassing the UI."""
        repo = JsonTransactionRepository(path=self.transactions_file)
        repo.load()
        ledger = Ledger(repo=repo, validator=Validator())
        return [ledger.record(**row) for row in rows]

    def stored(self) -> JsonTransactionRepository:
        """A fresh view of what is saved on disk."""
        repo = JsonTransactionRepository(path=self.transactions_file)
        repo.load()
        return repo


@pytest.fixture
def ui(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> UiHarness:
    clock = FixedClock(DEFAULT_TODAY)
    monkeypatch.setattr(services, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(services, "get_clock", lambda: clock)
    return UiHarness(tmp_path, clock)


def txn(type: str, amount: str, category: str, description: str, date: str) -> Dict[str, str]:
    """Keyword arguments for Ledger.record, written compactly in tests."""
    return dict(type=type, amount=amount, category=category, description=description, date=date)


def table(at: AppTest, *columns: str):
    """The table whose columns are exactly ``columns`` (tables have no keys in AppTest)."""
    for frame in at.dataframe:
        if list(frame.value.columns) == list(columns):
            return frame.value
    raise AssertionError(f"no table with columns {columns}")


SPENDING_COLUMNS = ("Category", "Spent")
TRENDS_COLUMNS = ("Month", "Income", "Expenses", "Net")
BUDGET_COLUMNS = ("Category", "Limit", "Spent", "Remaining", "Status")
BUDGET_RANGE_COLUMNS = ("Month",) + BUDGET_COLUMNS


def metric(at: AppTest, label: str):
    matches = [m for m in at.metric if m.label == label]
    assert matches, f"no metric labelled {label!r}; found {[m.label for m in at.metric]}"
    return matches[0]
