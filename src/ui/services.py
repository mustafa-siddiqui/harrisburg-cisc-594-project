"""Composition root: builds the repositories and services the pages use.

Streamlit reruns the whole script on every interaction. Each rerun calls
build_services(), which reloads the data files, so what the page shows
always matches what is saved.

Tests replace data_dir() and get_clock() to run the UI against temporary
files on a fixed date.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.application.analyzer import Analyzer
from src.application.budget_recommender import BudgetRecommender
from src.application.budget_service import BudgetService
from src.application.ledger import Ledger
from src.application.recurring_service import RecurringService
from src.domain.clock import Clock, SystemClock
from src.domain.validator import Validator
from src.repository.json_budget_repository import JsonBudgetRepository
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from src.repository.json_transaction_repository import JsonTransactionRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRANSACTIONS_FILE = "transactions.json"
BUDGETS_FILE = "budgets.json"
RECURRING_RULES_FILE = "recurring_rules.json"


def data_dir() -> Path:
    """Folder holding the JSON data files."""
    return PROJECT_ROOT / "data"


def get_clock() -> Clock:
    """The clock used for 'today'."""
    return SystemClock()


@dataclass(frozen=True)
class Services:
    clock: Clock
    transactions: JsonTransactionRepository
    ledger: Ledger
    analyzer: Analyzer
    budgets: BudgetService
    recommender: BudgetRecommender
    recurring: RecurringService


def build_services() -> Services:
    """Load all data files and wire up the services.

    Raises:
        PersistenceError, UnsupportedSchemaVersion: if a data file cannot be
            read. Nothing is written in that case.
    """
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)

    transactions = JsonTransactionRepository(path=folder / TRANSACTIONS_FILE)
    transactions.load()
    budgets = JsonBudgetRepository(path=folder / BUDGETS_FILE)
    budgets.load()
    rules = JsonRecurringRuleRepository(path=folder / RECURRING_RULES_FILE)
    rules.load()
    validator = Validator()
    clock = get_clock()

    return Services(
        clock=clock,
        transactions=transactions,
        ledger=Ledger(repo=transactions, validator=validator),
        analyzer=Analyzer(repo=transactions),
        budgets=BudgetService(budgets=budgets, transactions=transactions, validator=validator),
        recommender=BudgetRecommender(transactions=transactions, budgets=budgets),
        recurring=RecurringService(rules=rules, transactions=transactions, validator=validator, clock=clock),
    )
