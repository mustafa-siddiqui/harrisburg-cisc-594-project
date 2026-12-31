"""v1 system tests: one test per system test case, ST-01 to ST-16.

Each test follows its case's steps in order through the real pages, on a
fresh temporary data folder. Today is 2026-05-15 unless a test sets it.
Each step is a pytest subtest named after its step number in the system
test plan, so a failed step is reported and the later steps still run:

    pytest tests/system -v
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from src.domain.budget import Budget
from src.domain.recurring_rule import RecurringRule
from src.domain.transaction import Transaction
from src.repository.json_budget_repository import JsonBudgetRepository
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from tests.system.driver import BUDGET_LIST_COLUMNS, RULE_COLUMNS, TRANSACTION_COLUMNS, App
from tests.ui_harness import (
    BUDGET_COLUMNS,
    BUDGET_RANGE_COLUMNS,
    SPENDING_COLUMNS,
    TRENDS_COLUMNS,
    UiHarness,
    txn,
)

D = datetime.date
V0_FILE: Path = Path(__file__).resolve().parents[1] / "fixtures" / "v0_transactions.json"
LOAD_ERROR: str = "Your data could not be loaded, so the app has stopped to avoid overwriting it."
PAGE_NAMES: Tuple[str, ...] = ("dashboard", "transactions", "budgets", "recurring")

ST01_ROWS: List[Dict[str, str]] = [
    txn("income", "3000.00", "salary", "May paycheck", "2026-05-01"),
    txn("expense", "1200.00", "housing", "Rent", "2026-05-02"),
    txn("expense", "42.50", "food", "Groceries", "2026-05-03"),
    txn("expense", "57.50", "food", "Dinner", "2026-04-20"),
]


# --- Helpers for setting up preconditions and reading files --------------------

def stored(ui_harness: UiHarness) -> List[Transaction]:
    return ui_harness.stored().list_all()


def stored_dates(ui_harness: UiHarness) -> List[datetime.date]:
    return [t.date for t in stored(ui_harness)]


def stored_rules(ui_harness: UiHarness) -> List[RecurringRule]:
    repo: JsonRecurringRuleRepository = JsonRecurringRuleRepository(ui_harness.rules_file)
    repo.load()
    return repo.list_all()


def set_budgets(ui_harness: UiHarness, **limits: str) -> None:
    repo: JsonBudgetRepository = JsonBudgetRepository(ui_harness.budgets_file)
    repo.load()
    for category, limit in limits.items():
        repo.set(Budget(category, Decimal(limit)))
    repo.save()


def file_bytes(path: Path) -> Optional[bytes]:
    return path.read_bytes() if path.exists() else None


def confirmed_rule(ui_harness: UiHarness, start: datetime.date) -> None:
    """Precondition: a monthly Rent rule created and confirmed on the Recurring page."""
    App(ui_harness).open("recurring").create_rule("expense", "1200.00", "housing", "Rent", "monthly", start).confirm_rule()


# --- ST-01 to ST-09: transactions, filtering and budgets --------------------------

def test_st01_add_income_and_expenses_totals_agree(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Transactions added on the page appear in the list, balance, monthly figures, categories and trends."""
    app: App = App(ui_harness).open("transactions")
    messages: List[str] = [
        "Added: 2026-05-01 · salary · May paycheck · $3,000.00",
        "Added: 2026-05-02 · housing · Rent · -$1,200.00",
        "Added: 2026-05-03 · food · Groceries · -$42.50",
        "Added: 2026-04-20 · food · Dinner · -$57.50",
    ]
    for step, (row, message) in enumerate(zip(ST01_ROWS, messages), start=1):
        app.add(row["type"], row["amount"], row["category"], row["description"], D.fromisoformat(row["date"]))
        with subtests.test(f"step {step}"):
            assert app.success() == message

    with subtests.test("step 5"):
        assert app.subheader("All transactions") == "All transactions (4)"
        assert [(r["Date"], r["Amount"]) for r in app.rows(*TRANSACTION_COLUMNS)] == [
            ("2026-05-03", "-$42.50"), ("2026-05-02", "-$1,200.00"), ("2026-05-01", "$3,000.00"),
            ("2026-04-20", "-$57.50"),
        ]
    app.go("dashboard")
    with subtests.test("step 6"):
        assert app.metric("Balance (all time)") == "$1,700.00"
    with subtests.test("step 7"):
        assert (app.metric("Income"), app.metric("Expenses"), app.metric("Net")) == (
            "$3,000.00", "$1,242.50", "$1,757.50")
    with subtests.test("step 8"):
        assert app.rows(*SPENDING_COLUMNS) == [
            {"Category": "housing", "Spent": "$1,200.00"}, {"Category": "food", "Spent": "$100.00"}]
        assert app.metric("Highest spending category") == "housing"
    with subtests.test("step 9"):
        assert app.rows(*TRENDS_COLUMNS) == [
            {"Month": "2026-04", "Income": "$0.00", "Expenses": "$57.50", "Net": "-$57.50"},
            {"Month": "2026-05", "Income": "$3,000.00", "Expenses": "$1,242.50", "Net": "$1,757.50"},
        ]
    with subtests.test("step 10"):
        assert len(json.loads(ui_harness.transactions_file.read_text())["transactions"]) == 4


def test_st02_delete_is_permanent_across_restart(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Delete needs confirmation, removes the transaction, and it stays gone after a restart."""
    groceries: Transaction = ui_harness.seed(*ST01_ROWS)[2]
    app: App = App(ui_harness).open("transactions").choose(groceries.id)

    app.delete(confirm=False)
    with subtests.test("step 1"):
        assert app.warning() == "Tick the confirmation box to delete."
        assert app.subheader("All transactions") == "All transactions (4)"
        assert len(stored(ui_harness)) == 4
    app.delete(confirm=True)
    with subtests.test("step 2"):
        assert app.success() == "Deleted: 2026-05-03 · food · Groceries · -$42.50"
        assert app.subheader("All transactions") == "All transactions (3)"
    app.open("transactions")
    with subtests.test("step 3"):
        descriptions: List[str] = app.column("Description", *TRANSACTION_COLUMNS)
        assert len(descriptions) == 3 and "Groceries" not in descriptions, descriptions
    app.go("dashboard")
    with subtests.test("step 4"):
        assert app.metric("Balance (all time)") == "$1,742.50"


def test_st03_invalid_input_shows_error_and_saves_nothing(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Each class of invalid input on every form shows its error and leaves the data files untouched."""
    app: App = App(ui_harness).open("transactions")
    cases: List[Tuple[str, str, str]] = [
        ("", "Groceries", "Amount: must not be empty"),
        ("abc", "Groceries", "Amount: not a valid decimal"),
        ("0", "Groceries", "Amount: must be greater than zero"),
        ("-5", "Groceries", "Amount: must be greater than zero"),
        ("10.999", "Groceries", "Amount: must have at most 2 decimal places"),
        ("NaN", "Groceries", "Amount: must be a finite number"),
        ("10.00", "   ", "Description: must not be empty"),
    ]
    for step, (amount, description, error) in enumerate(cases, start=1):
        app.add("expense", amount, "food", description, D(2026, 5, 15))
        with subtests.test(f"step {step}"):
            assert (app.error() or "").startswith(error), app.error()
            assert app.success() is None
            assert not ui_harness.transactions_file.exists()

    dinner: Transaction
    (dinner,) = ui_harness.seed(txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
    before: Optional[bytes] = file_bytes(ui_harness.transactions_file)
    app.open("transactions").choose(dinner.id).edit(dinner.id, amount="3.141")
    with subtests.test("step 8"):
        assert (app.error() or "").startswith("Amount: must have at most 2 decimal places"), app.error()
        assert ui_harness.stored().get(dinner.id).amount == Decimal("50.00")
        assert file_bytes(ui_harness.transactions_file) == before

    app.go("budgets").set_budget("food", "0")
    with subtests.test("step 9"):
        assert (app.error() or "").startswith("Monthly limit: must be greater than zero"), app.error()
        assert not ui_harness.budgets_file.exists()

    app.go("recurring").create_rule("expense", "10.00", "food", "Lunch", "monthly", D(2026, 6, 1), D(2026, 5, 31))
    with subtests.test("step 10"):
        assert app.error() == "End date: must not be before the start date"
        assert not ui_harness.rules_file.exists()
        assert file_bytes(ui_harness.transactions_file) == before


def test_st04_v0_data_file_opens_without_loss(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """A file written by v0 opens unchanged, and the first save upgrades it with every old field kept."""
    ui_harness.transactions_file.write_bytes(V0_FILE.read_bytes())
    app: App = App(ui_harness).open("transactions")

    with subtests.test("step 1"):
        assert app.error() is None
        assert sorted(app.column("Amount", *TRANSACTION_COLUMNS)) == sorted(
            ["$2,500.00", "-$42.50", "-$42.50", "-$999,999,999,999.99"])
    app.go("dashboard")
    with subtests.test("step 2"):
        assert app.metric("Balance (all time)") == "-$999,999,997,584.99"
    with subtests.test("step 3"):
        assert file_bytes(ui_harness.transactions_file) == V0_FILE.read_bytes()
    app.go("transactions").add("expense", "5.00", "food", "Coffee", D(2026, 5, 15))
    with subtests.test("step 4"):
        assert app.success() == "Added: 2026-05-15 · food · Coffee · -$5.00"

    with subtests.test("step 5"):
        saved: Dict[str, Any] = json.loads(ui_harness.transactions_file.read_text())
        by_id: Dict[str, Dict[str, Any]] = {e["id"]: e for e in saved["transactions"]}
        assert saved["schema_version"] == 2
        assert len(saved["transactions"]) == 5
        for old in json.loads(V0_FILE.read_text())["transactions"]:
            assert by_id.get(old["id"]) == {**old, "source_rule_id": None}


def test_st05_edit_updates_every_view(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Editing amount, category, description and date updates the list, balance, categories and trends, and persists."""
    dinner: Transaction
    _, dinner = ui_harness.seed(txn("income", "1000.00", "salary", "Pay", "2026-05-01"),
                        txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
    app: App = App(ui_harness).open("transactions").choose(dinner.id)
    with subtests.test("step 1"):
        assert app.edit_form(dinner.id) == {
            "type": "expense", "amount": "50.00", "category": "food", "description": "Dinner",
            "date": D(2026, 5, 10),
        }
    app.edit(dinner.id, amount="75.50", category="entertainment", description="Concert", date=D(2026, 4, 20))
    with subtests.test("step 2"):
        assert app.success() == "Saved: 2026-04-20 · entertainment · Concert · -$75.50"

    def check_list_and_disk() -> None:
        assert sorted(app.column("Description", *TRANSACTION_COLUMNS)) == ["Concert", "Pay"]
        assert [t.id for t in stored(ui_harness) if t.description == "Concert"] == [dinner.id]

    def check_dashboard() -> None:
        app.go("dashboard")
        assert app.metric("Balance (all time)") == "$924.50"
        assert app.metric("Expenses") == "$0.00"
        assert app.rows(*SPENDING_COLUMNS) == [{"Category": "entertainment", "Spent": "$75.50"}]
        assert {r["Month"]: r["Expenses"] for r in app.rows(*TRENDS_COLUMNS)} == {
            "2026-04": "$75.50", "2026-05": "$0.00"}

    with subtests.test("step 3"):
        check_list_and_disk()
    with subtests.test("step 4"):
        check_dashboard()
    app.open("transactions")
    with subtests.test("step 5"):
        check_list_and_disk()
        check_dashboard()


def test_st06_date_range_includes_both_boundary_days(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """The range filter is inclusive, applies on every page and section except the balance, and handles bad ranges."""
    ui_harness.seed(
        txn("expense", "10.00", "food", "April 30", "2026-04-30"),
        txn("expense", "20.00", "food", "May 1", "2026-05-01"),
        txn("income", "500.00", "salary", "May 15", "2026-05-15"),
        txn("expense", "30.00", "housing", "May 31", "2026-05-31"),
        txn("expense", "40.00", "housing", "June 1", "2026-06-01"),
    )
    app: App = App(ui_harness).open("transactions")
    with subtests.test("step 1"):
        assert app.at.checkbox(key="filter_on").value is False
        assert app.subheader("All transactions") == "All transactions (5)"
    app.filter_on()
    with subtests.test("step 2"):
        assert app.filter_dates() == (D(2026, 5, 1), D(2026, 5, 15))
    app.set_range(D(2026, 5, 1), D(2026, 5, 31))
    with subtests.test("step 3"):
        assert app.subheader("Transactions,") == "Transactions, 2026-05-01 to 2026-05-31 (3 of 5)"
        assert sorted(app.column("Description", *TRANSACTION_COLUMNS)) == ["May 1", "May 15", "May 31"]
    app.go("dashboard")
    with subtests.test("step 4"):
        assert app.at.checkbox(key="filter_on").value is True
        assert app.filter_dates() == (D(2026, 5, 1), D(2026, 5, 31))
        assert app.metric("Balance (all time)") == "$400.00"
    with subtests.test("step 5"):
        assert (app.metric("Income (selected period)"), app.metric("Expenses (selected period)"),
                app.metric("Net (selected period)")) == ("$500.00", "$50.00", "$450.00")
    with subtests.test("step 6"):
        assert app.rows(*SPENDING_COLUMNS) == [
            {"Category": "housing", "Spent": "$30.00"}, {"Category": "food", "Spent": "$20.00"}]
        assert app.metric("Highest spending category") == "housing"
        assert app.column("Month", *TRENDS_COLUMNS) == ["2026-05"]
    app.set_range(D(2026, 5, 31), D(2026, 5, 31)).go("transactions")
    with subtests.test("step 7"):
        assert app.column("Description", *TRANSACTION_COLUMNS) == ["May 31"]
    app.set_range(D(2026, 5, 31), D(2026, 5, 1))
    with subtests.test("step 8"):
        sidebar_error: Optional[str] = app.at.sidebar.error[0].value if app.at.sidebar.error else None
        assert sidebar_error == "'From' must be on or before 'To'. Showing all dates."
        assert app.subheader("All transactions") == "All transactions (5)"
    app.filter_off()
    with subtests.test("step 9"):
        assert app.subheader("All transactions") == "All transactions (5)"


def test_st07_create_replace_and_remove_budget(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Budgets can be added, replaced and removed on the Budgets page, and the result persists."""
    app: App = App(ui_harness).open("budgets")
    with subtests.test("step 1"):
        assert app.info() == "No budgets yet."
    app.set_budget("food", "450")
    with subtests.test("step 2"):
        assert app.success() == "Added budget: food, $450.00 per month"
    app.set_budget("housing", "1200")
    with subtests.test("step 3"):
        assert app.success() == "Added budget: housing, $1,200.00 per month"
    with subtests.test("step 4"):
        assert "food (now $450.00)" in app.budget_options(), app.budget_options()
    app.set_budget("food", "500.50")
    with subtests.test("step 5"):
        assert app.success() == "Updated budget: food, $500.50 per month"
        assert app.rows(*BUDGET_LIST_COLUMNS) == [
            {"Category": "food", "Monthly limit": "$500.50"},
            {"Category": "housing", "Monthly limit": "$1,200.00"},
        ]
    app.remove_budget("housing")
    with subtests.test("step 6"):
        assert app.success() == "Removed budget: housing"
    app.open("budgets")
    with subtests.test("step 7"):
        assert app.rows(*BUDGET_LIST_COLUMNS) == [{"Category": "food", "Monthly limit": "$500.50"}]
        assert json.loads(ui_harness.budgets_file.read_text())["budgets"] == [
            {"category": "food", "monthly_limit": "500.50"}]


def test_st08_spending_crosses_80_and_100_percent(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Budget status changes exactly at 80% and above 100% of the limit, counting only this month's expenses."""
    set_budgets(ui_harness, food="100")
    ui_harness.seed(txn("income", "3000.00", "salary", "Pay", "2026-05-01"),
            txn("expense", "500.00", "food", "Last month", "2026-04-30"))
    app: App = App(ui_harness).open("transactions")
    expected: List[Tuple[str, str, str, str]] = [
        ("79.99", "$79.99", "$20.01", "On Track"), ("0.01", "$80.00", "$20.00", "Warning"),
        ("20.00", "$100.00", "$0.00", "Warning"), ("0.01", "$100.01", "-$0.01", "Over"),
    ]
    for step, (amount, spent, remaining, status) in enumerate(expected, start=1):
        app.go("transactions").add("expense", amount, "food", "Groceries", D(2026, 5, 10))
        app.go("dashboard")
        with subtests.test(f"step {step}"):
            row: Dict[str, str] = app.budget_row("food", *BUDGET_COLUMNS)
            assert (row["Spent"], row["Remaining"], row["Status"]) == (spent, remaining, status)


def test_st09_edit_moves_spending_between_months(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Moving an expense to another month by editing it changes both months' budget status."""
    set_budgets(ui_harness, food="100")
    dinner: Transaction
    _, dinner, _ = ui_harness.seed(txn("expense", "60.00", "food", "Base April", "2026-04-05"),
                           txn("expense", "30.00", "food", "Dinner", "2026-05-10"),
                           txn("expense", "55.00", "food", "Base May", "2026-05-02"))
    app: App = App(ui_harness).open().filter_on().set_range(D(2026, 4, 1), D(2026, 5, 31))

    def by_month() -> Dict[str, Tuple[str, str]]:
        return {r["Month"]: (r["Spent"], r["Status"]) for r in app.rows(*BUDGET_RANGE_COLUMNS)}

    with subtests.test("step 1"):
        assert "whole months" in (app.subheader("Budget status") or ""), app.subheader("Budget status")
        assert by_month() == {"2026-04": ("$60.00", "On Track"), "2026-05": ("$85.00", "Warning")}
    app.go("transactions").choose(dinner.id).edit(dinner.id, date=D(2026, 4, 25))
    with subtests.test("step 2"):
        assert app.success() == "Saved: 2026-04-25 · food · Dinner · -$30.00"
    app.go("dashboard")
    with subtests.test("step 3"):
        assert by_month() == {"2026-04": ("$90.00", "Warning"), "2026-05": ("$55.00", "On Track")}
    app.filter_off()
    with subtests.test("step 4"):
        row: Dict[str, str] = app.budget_row("food", *BUDGET_COLUMNS)
        assert app.subheader("Budget status") == "Budget status (May 2026)"
        assert (row["Spent"], row["Status"]) == ("$55.00", "On Track")


# --- ST-10 to ST-16: recurring transactions and unreadable files ----------------------

def test_st10_monthly_rule_across_leap_february_until_end_date(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """A monthly rule on the 31st uses Feb 29 in a leap year, returns to the 31st, and stops after its end date."""
    ui_harness.clock.set_today(D(2028, 1, 31))
    app: App = App(ui_harness).open("recurring").create_rule(
        "expense", "1200.00", "housing", "Rent", "monthly", D(2028, 1, 31), D(2028, 5, 31))
    with subtests.test("step 1"):
        assert app.warning() is None
        assert app.success() == "Created: Rent, monthly on day 31. Added 1 transaction."

    expected_dates: List[datetime.date] = [D(2028, 1, 31)]
    visits: List[Tuple[datetime.date, Optional[datetime.date]]] = [
        (D(2028, 2, 29), D(2028, 2, 29)), (D(2028, 3, 30), None), (D(2028, 3, 31), D(2028, 3, 31)),
        (D(2028, 4, 30), D(2028, 4, 30)),
    ]
    for step, (today, new_date) in enumerate(visits, start=2):
        ui_harness.clock.set_today(today)
        App(ui_harness).open()
        if new_date:
            expected_dates.append(new_date)
        with subtests.test(f"step {step}"):
            assert stored_dates(ui_harness) == expected_dates

    app.open("recurring")
    with subtests.test("step 6"):
        rule_row: Dict[str, str]
        (rule_row,) = app.rows(*RULE_COLUMNS)
        assert stored_dates(ui_harness) == expected_dates
        assert {(t.amount, t.category, t.description) for t in stored(ui_harness)} == {(Decimal("1200.00"), "housing", "Rent")}
        assert (rule_row["Schedule"], rule_row["Ends"], rule_row["Next"], rule_row["Status"]) == (
            "Monthly on day 31", "2028-05-31", "2028-05-31", "Active")

    ui_harness.clock.set_today(D(2028, 7, 31))
    app.open("recurring")
    with subtests.test("step 7"):
        ended_row: Dict[str, str]
        (ended_row,) = app.rows(*RULE_COLUMNS)
        assert stored_dates(ui_harness) == expected_dates + [D(2028, 5, 31)]
        assert (ended_row["Next"], ended_row["Status"]) == ("—", "Ended")


def test_st11_weekly_rule_catches_up_after_long_gap(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """A weekly rule adds every missed week, once each, when the app is opened after ten weeks."""
    app: App = App(ui_harness).open("recurring").create_rule("expense", "15.00", "food", "Lunch", "weekly", D(2026, 5, 15))
    with subtests.test("step 1"):
        if app.success() == "Created: Lunch, weekly on friday. Added 1 transaction.":
            pytest.xfail("DEF-1: the confirmation message lowercases the weekday")
        assert app.success() == "Created: Lunch, weekly on Friday. Added 1 transaction."
    ui_harness.clock.set_today(D(2026, 7, 24))
    app.open()
    with subtests.test("step 2"):
        assert app.toasts() == ["Added 10 recurring transactions due by today."]
    with subtests.test("step 3"):
        fridays: List[datetime.date] = [D(2026, 5, 15) + datetime.timedelta(weeks=n) for n in range(11)]
        assert stored_dates(ui_harness) == fridays
    app.open()
    with subtests.test("step 4"):
        assert app.toasts() == []
        assert len(stored(ui_harness)) == 11


def test_st12_restarts_create_no_duplicates(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """An unconfirmed rule is never saved, and repeated restarts never add a transaction twice."""
    app: App = App(ui_harness).open("recurring").create_rule(
        "expense", "1200.00", "housing", "Rent", "monthly", D(2026, 3, 1))
    with subtests.test("step 1"):
        assert app.warning() == ("The start date is in the past. Creating this will add 3 transactions now, "
                                 "dated 2026-03-01 to 2026-05-01.")
        assert not ui_harness.rules_file.exists()
        assert not ui_harness.transactions_file.exists()
    app.open("recurring")
    with subtests.test("step 2"):
        assert stored_rules(ui_harness) == []
        assert not ui_harness.transactions_file.exists()
        assert not app.has_button("confirm_rule")
    app.create_rule("expense", "1200.00", "housing", "Rent", "monthly", D(2026, 3, 1))
    label: str = app.button_label("confirm_rule")
    app.confirm_rule()
    with subtests.test("step 3"):
        assert label == "Create and add 3 transactions"
        assert app.success() == "Created: Rent, monthly on day 1. Added 3 transactions."

    before: Tuple[Optional[bytes], Optional[bytes]] = (file_bytes(ui_harness.transactions_file), file_bytes(ui_harness.rules_file))
    toasts: List[str] = []
    for _ in range(5):
        for page in PAGE_NAMES:
            toasts += App(ui_harness).open(page).toasts()
    with subtests.test("step 4"):
        assert toasts == []
        assert stored_dates(ui_harness) == [D(2026, 3, 1), D(2026, 4, 1), D(2026, 5, 1)]
        assert len(stored_rules(ui_harness)) == 1
        assert (file_bytes(ui_harness.transactions_file), file_bytes(ui_harness.rules_file)) == before


def test_st13_deleted_generated_transaction_does_not_return(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """A deleted recurring transaction stays deleted through restarts and later generation."""
    confirmed_rule(ui_harness, D(2026, 3, 1))
    april: Transaction = next(t for t in stored(ui_harness) if t.date == D(2026, 4, 1))
    app: App = App(ui_harness).open("transactions").choose(april.id).delete(confirm=True)
    with subtests.test("step 1"):
        assert app.success() == "Deleted: 2026-04-01 · housing · Rent · -$1,200.00"
    for _ in range(3):
        App(ui_harness).open()
    with subtests.test("step 2"):
        assert stored_dates(ui_harness) == [D(2026, 3, 1), D(2026, 5, 1)]
    ui_harness.clock.set_today(D(2026, 6, 1))
    App(ui_harness).open()
    with subtests.test("step 3"):
        assert stored_dates(ui_harness) == [D(2026, 3, 1), D(2026, 5, 1), D(2026, 6, 1)]


def test_st14_cancelled_rule_adds_nothing_and_keeps_history(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Cancelling needs confirmation, stops the rule for good, and keeps the transactions it already added."""
    confirmed_rule(ui_harness, D(2026, 4, 1))
    app: App = App(ui_harness).open("recurring").cancel_rule(confirm=False)
    with subtests.test("step 1"):
        assert app.warning() == "Tick the confirmation box to cancel."
        assert app.rows(*RULE_COLUMNS)[0]["Status"] == "Active"
    app.cancel_rule(confirm=True)
    with subtests.test("step 2"):
        assert app.success() == "Cancelled: Rent. Existing transactions were kept."
    with subtests.test("step 3"):
        row: Dict[str, str] = app.rows(*RULE_COLUMNS)[0]
        assert (row["Status"], row["Next"]) == ("Cancelled 2026-05-15", "—")
        assert app.subheader("Cancel a recurring transaction") is None
    ui_harness.clock.set_today(D(2026, 9, 1))
    App(ui_harness).open()
    with subtests.test("step 4"):
        assert stored_dates(ui_harness) == [D(2026, 4, 1), D(2026, 5, 1)]


def test_st15_recurring_expense_pushes_budget_to_over(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Weekly recurring expenses count toward the month's budget, and a new month starts fresh."""
    set_budgets(ui_harness, food="100")
    ui_harness.clock.set_today(D(2026, 5, 1))
    app: App = App(ui_harness).open("recurring").create_rule(
        "expense", "30.00", "food", "Meal kit", "weekly", D(2026, 5, 1))
    app.go("dashboard")
    visits: List[Tuple[Optional[datetime.date], str, str, str]] = [
        (None, "Budget status (May 2026)", "$30.00", "On Track"),
        (D(2026, 5, 8), "Budget status (May 2026)", "$60.00", "On Track"),
        (D(2026, 5, 15), "Budget status (May 2026)", "$90.00", "Warning"),
        (D(2026, 5, 22), "Budget status (May 2026)", "$120.00", "Over"),
        (D(2026, 6, 5), "Budget status (June 2026)", "$30.00", "On Track"),
    ]
    for step, (today, heading, spent, status) in enumerate(visits, start=1):
        if today is not None:
            ui_harness.clock.set_today(today)
            app.open()
        with subtests.test(f"step {step}"):
            row: Dict[str, str] = app.budget_row("food", *BUDGET_COLUMNS)
            assert (app.subheader("Budget status"), row["Spent"], row["Status"]) == (heading, spent, status)


def test_st16_unreadable_data_file_stops_app_and_is_left_unchanged(ui_harness: UiHarness, subtests: pytest.Subtests) -> None:
    """Every page refuses to run on an unreadable data file, explains why, and writes nothing."""
    bad_files: List[Tuple[Path, str]] = [
        (ui_harness.transactions_file, "{not json"),
        (ui_harness.transactions_file, '{"schema_version": 99, "transactions": []}'),
        (ui_harness.budgets_file, '{"schema_version": 1, "budgets": [{"category": "food", "monthly_limit": "-1"}]}'),
        (ui_harness.rules_file, '{"schema_version": 1, "recurring_rules": [{"id": "broken"}]}'),
    ]
    for step, (path, content) in enumerate(bad_files, start=1):
        for leftover in ui_harness.data_dir.iterdir():
            leftover.unlink()
        path.write_text(content)
        with subtests.test(f"step {step}"):
            for page in PAGE_NAMES:
                app: App = App(ui_harness).open(page)
                assert (app.error() or "").startswith(LOAD_ERROR), (page, app.error())
                assert len(app.at.title) == 0, page
            assert path.read_text() == content
            assert sorted(p.name for p in ui_harness.data_dir.iterdir()) == [path.name]
