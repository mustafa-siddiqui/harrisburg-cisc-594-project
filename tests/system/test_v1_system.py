"""v1 system tests: one test per system test case, ST-01 to ST-16.

Each test follows its case's steps in order through the real pages, on a
fresh temporary data folder. Today is 2026-05-15 unless a test sets it.
Step numbers match the system test plan.
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.domain.budget import Budget
from src.repository.json_budget_repository import JsonBudgetRepository
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from tests.conftest import BUDGET_COLUMNS, BUDGET_RANGE_COLUMNS, SPENDING_COLUMNS, TRENDS_COLUMNS, txn
from tests.system.driver import BUDGET_LIST_COLUMNS, RULE_COLUMNS, TRANSACTION_COLUMNS, App

D = datetime.date
V0_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "v0_transactions.json"
LOAD_ERROR = "Your data could not be loaded, so the app has stopped to avoid overwriting it."

ST01_ROWS = [
    txn("income", "3000.00", "salary", "May paycheck", "2026-05-01"),
    txn("expense", "1200.00", "housing", "Rent", "2026-05-02"),
    txn("expense", "42.50", "food", "Groceries", "2026-05-03"),
    txn("expense", "57.50", "food", "Dinner", "2026-04-20"),
]


# --- Helpers for setting up preconditions and reading files --------------------

def stored(ui):
    return ui.stored().list_all()


def stored_dates(ui):
    return [t.date for t in stored(ui)]


def stored_rules(ui):
    repo = JsonRecurringRuleRepository(ui.rules_file)
    repo.load()
    return repo.list_all()


def set_budgets(ui, **limits: str) -> None:
    repo = JsonBudgetRepository(ui.budgets_file)
    repo.load()
    for category, limit in limits.items():
        repo.set(Budget(category, Decimal(limit)))
    repo.save()


def file_bytes(path: Path):
    return path.read_bytes() if path.exists() else None


def confirmed_rule(ui, start: datetime.date) -> None:
    """Precondition: a monthly Rent rule created and confirmed on the Recurring page."""
    App(ui).open("recurring").create_rule("expense", "1200.00", "housing", "Rent", "monthly", start).confirm_rule()


# --- ST-01 to ST-09: transactions, filtering and budgets --------------------------

def test_st01_add_income_and_expenses_totals_agree(ui, steps) -> None:
    """Transactions added on the page appear in the list, balance, monthly figures, categories and trends."""
    app = App(ui).open("transactions")
    expected = [
        "Added: 2026-05-01 · salary · May paycheck · $3,000.00",
        "Added: 2026-05-02 · housing · Rent · -$1,200.00",
        "Added: 2026-05-03 · food · Groceries · -$42.50",
        "Added: 2026-04-20 · food · Dinner · -$57.50",
    ]
    for step, (row, message) in enumerate(zip(ST01_ROWS, expected), start=1):
        app.add(row["type"], row["amount"], row["category"], row["description"], D.fromisoformat(row["date"]))
        steps.check(step, app.success(), message)

    steps.check(5, (app.subheader("All transactions"),
                    [(r["Date"], r["Amount"]) for r in app.rows(*TRANSACTION_COLUMNS)]),
                ("All transactions (4)",
                 [("2026-05-03", "-$42.50"), ("2026-05-02", "-$1,200.00"), ("2026-05-01", "$3,000.00"),
                  ("2026-04-20", "-$57.50")]))
    app.go("dashboard")
    steps.check(6, app.metric("Balance (all time)"), "$1,700.00")
    steps.check(7, (app.metric("Income"), app.metric("Expenses"), app.metric("Net")),
                ("$3,000.00", "$1,242.50", "$1,757.50"))
    steps.check(8, (app.rows(*SPENDING_COLUMNS), app.metric("Highest spending category")),
                ([{"Category": "housing", "Spent": "$1,200.00"}, {"Category": "food", "Spent": "$100.00"}], "housing"))
    steps.check(9, app.rows(*TRENDS_COLUMNS), [
        {"Month": "2026-04", "Income": "$0.00", "Expenses": "$57.50", "Net": "-$57.50"},
        {"Month": "2026-05", "Income": "$3,000.00", "Expenses": "$1,242.50", "Net": "$1,757.50"},
    ])
    steps.check(10, len(json.loads(ui.transactions_file.read_text())["transactions"]), 4)
    steps.finish()


def test_st02_delete_is_permanent_across_restart(ui, steps) -> None:
    """Delete needs confirmation, removes the transaction, and it stays gone after a restart."""
    groceries = ui.seed(*ST01_ROWS)[2]
    app = App(ui).open("transactions").choose(groceries.id)

    app.delete(confirm=False)
    steps.check(1, (app.warning(), app.subheader("All transactions"), len(stored(ui))),
                ("Tick the confirmation box to delete.", "All transactions (4)", 4))
    app.delete(confirm=True)
    steps.check(2, (app.success(), app.subheader("All transactions")),
                ("Deleted: 2026-05-03 · food · Groceries · -$42.50", "All transactions (3)"))
    app.open("transactions")
    descriptions = app.column("Description", *TRANSACTION_COLUMNS)
    steps.check_that(3, descriptions, len(descriptions) == 3 and "Groceries" not in descriptions,
                     "3 transactions, Groceries not listed")
    app.go("dashboard")
    steps.check(4, app.metric("Balance (all time)"), "$1,742.50")
    steps.finish()


def test_st03_invalid_input_shows_error_and_saves_nothing(ui, steps) -> None:
    """Each class of invalid input on every form shows its error and leaves the data files untouched."""
    app = App(ui).open("transactions")
    cases = [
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
        actual = app.error()
        steps.check_that(step, (actual, app.success(), ui.transactions_file.exists()),
                         bool(actual) and actual.startswith(error) and app.success() is None
                         and not ui.transactions_file.exists(),
                         f"error starting {error!r}; nothing saved")

    (dinner,) = ui.seed(txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
    before = file_bytes(ui.transactions_file)
    app.open("transactions").choose(dinner.id).edit(dinner.id, amount="3.141")
    actual = app.error()
    steps.check_that(8, (actual, str(ui.stored().get(dinner.id).amount)),
                     bool(actual) and actual.startswith("Amount: must have at most 2 decimal places")
                     and file_bytes(ui.transactions_file) == before,
                     "decimal-places error; Dinner still 50.00; file unchanged")

    app.go("budgets").set_budget("food", "0")
    actual = app.error()
    steps.check_that(9, (actual, ui.budgets_file.exists()),
                     bool(actual) and actual.startswith("Monthly limit: must be greater than zero")
                     and not ui.budgets_file.exists(),
                     "limit error; no budgets file")

    app.go("recurring").create_rule("expense", "10.00", "food", "Lunch", "monthly", D(2026, 6, 1), D(2026, 5, 31))
    actual = app.error()
    steps.check_that(10, (actual, ui.rules_file.exists()),
                     actual == "End date: must not be before the start date" and not ui.rules_file.exists()
                     and file_bytes(ui.transactions_file) == before,
                     "end-date error; no rules file; transactions unchanged")
    steps.finish()


def test_st04_v0_data_file_opens_without_loss(ui, steps) -> None:
    """A file written by v0 opens unchanged, and the first save upgrades it with every old field kept."""
    ui.transactions_file.write_bytes(V0_FILE.read_bytes())
    app = App(ui).open("transactions")

    amounts = sorted(app.column("Amount", *TRANSACTION_COLUMNS))
    steps.check(1, (app.error(), amounts),
                (None, sorted(["$2,500.00", "-$42.50", "-$42.50", "-$999,999,999,999.99"])))
    app.go("dashboard")
    steps.check(2, app.metric("Balance (all time)"), "-$999,999,997,584.99")
    steps.check(3, file_bytes(ui.transactions_file) == V0_FILE.read_bytes(), True)
    app.go("transactions").add("expense", "5.00", "food", "Coffee", D(2026, 5, 15))
    steps.check(4, app.success(), "Added: 2026-05-15 · food · Coffee · -$5.00")

    saved = json.loads(ui.transactions_file.read_text())
    by_id = {e["id"]: e for e in saved["transactions"]}
    originals_kept = all(
        by_id.get(old["id"]) == {**old, "source_rule_id": None}
        for old in json.loads(V0_FILE.read_text())["transactions"]
    )
    steps.check(5, (saved["schema_version"], len(saved["transactions"]), originals_kept), (2, 5, True))
    steps.finish()


def test_st05_edit_updates_every_view(ui, steps) -> None:
    """Editing amount, category, description and date updates the list, balance, categories and trends, and persists."""
    _, dinner = ui.seed(txn("income", "1000.00", "salary", "Pay", "2026-05-01"),
                        txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
    app = App(ui).open("transactions").choose(dinner.id)
    steps.check(1, app.edit_form(dinner.id),
                {"type": "expense", "amount": "50.00", "category": "food", "description": "Dinner",
                 "date": D(2026, 5, 10)})
    app.edit(dinner.id, amount="75.50", category="entertainment", description="Concert", date=D(2026, 4, 20))
    steps.check(2, app.success(), "Saved: 2026-04-20 · entertainment · Concert · -$75.50")

    def list_and_disk():
        descriptions = sorted(app.column("Description", *TRANSACTION_COLUMNS))
        return descriptions, [str(t.id) for t in stored(ui) if t.description == "Concert"]

    def dashboard():
        app.go("dashboard")
        trends = {r["Month"]: r["Expenses"] for r in app.rows(*TRENDS_COLUMNS)}
        return (app.metric("Balance (all time)"), app.metric("Expenses"), app.rows(*SPENDING_COLUMNS), trends)

    expected_list = (["Concert", "Pay"], [str(dinner.id)])
    expected_dashboard = ("$924.50", "$0.00", [{"Category": "entertainment", "Spent": "$75.50"}],
                          {"2026-04": "$75.50", "2026-05": "$0.00"})
    steps.check(3, list_and_disk(), expected_list)
    steps.check(4, dashboard(), expected_dashboard)
    app.open("transactions")
    steps.check(5, (list_and_disk(), dashboard()), (expected_list, expected_dashboard))
    steps.finish()


def test_st06_date_range_includes_both_boundary_days(ui, steps) -> None:
    """The range filter is inclusive, applies on every page and section except the balance, and handles bad ranges."""
    ui.seed(
        txn("expense", "10.00", "food", "April 30", "2026-04-30"),
        txn("expense", "20.00", "food", "May 1", "2026-05-01"),
        txn("income", "500.00", "salary", "May 15", "2026-05-15"),
        txn("expense", "30.00", "housing", "May 31", "2026-05-31"),
        txn("expense", "40.00", "housing", "June 1", "2026-06-01"),
    )
    app = App(ui).open("transactions")
    steps.check(1, (app.at.checkbox(key="filter_on").value, app.subheader("All transactions")),
                (False, "All transactions (5)"))
    app.filter_on()
    steps.check(2, app.filter_dates(), (D(2026, 5, 1), D(2026, 5, 15)))
    app.set_range(D(2026, 5, 1), D(2026, 5, 31))
    steps.check(3, (app.subheader("Transactions,"), sorted(app.column("Description", *TRANSACTION_COLUMNS))),
                ("Transactions, 2026-05-01 to 2026-05-31 (3 of 5)", ["May 1", "May 15", "May 31"]))
    app.go("dashboard")
    steps.check(4, (app.at.checkbox(key="filter_on").value, app.filter_dates(), app.metric("Balance (all time)")),
                (True, (D(2026, 5, 1), D(2026, 5, 31)), "$400.00"))
    steps.check(5, (app.metric("Income (selected period)"), app.metric("Expenses (selected period)"),
                    app.metric("Net (selected period)")), ("$500.00", "$50.00", "$450.00"))
    steps.check(6, (app.rows(*SPENDING_COLUMNS), app.metric("Highest spending category"),
                    app.column("Month", *TRENDS_COLUMNS)),
                ([{"Category": "housing", "Spent": "$30.00"}, {"Category": "food", "Spent": "$20.00"}],
                 "housing", ["2026-05"]))
    app.set_range(D(2026, 5, 31), D(2026, 5, 31)).go("transactions")
    steps.check(7, app.column("Description", *TRANSACTION_COLUMNS), ["May 31"])
    app.set_range(D(2026, 5, 31), D(2026, 5, 1))
    sidebar_error = app.at.sidebar.error[0].value if app.at.sidebar.error else None
    steps.check(8, (sidebar_error, app.subheader("All transactions")),
                ("'From' must be on or before 'To'. Showing all dates.", "All transactions (5)"))
    app.filter_off()
    steps.check(9, app.subheader("All transactions"), "All transactions (5)")
    steps.finish()


def test_st07_create_replace_and_remove_budget(ui, steps) -> None:
    """Budgets can be added, replaced and removed on the Budgets page, and the result persists."""
    app = App(ui).open("budgets")
    steps.check(1, app.info(), "No budgets yet.")
    app.set_budget("food", "450")
    steps.check(2, app.success(), "Added budget: food, $450.00 per month")
    app.set_budget("housing", "1200")
    steps.check(3, app.success(), "Added budget: housing, $1,200.00 per month")
    steps.check_that(4, app.budget_options(), "food (now $450.00)" in app.budget_options(),
                     "food shown as 'food (now $450.00)'")
    app.set_budget("food", "500.50")
    steps.check(5, (app.success(), app.rows(*BUDGET_LIST_COLUMNS)),
                ("Updated budget: food, $500.50 per month",
                 [{"Category": "food", "Monthly limit": "$500.50"},
                  {"Category": "housing", "Monthly limit": "$1,200.00"}]))
    app.remove_budget("housing")
    steps.check(6, app.success(), "Removed budget: housing")
    app.open("budgets")
    steps.check(7, (app.rows(*BUDGET_LIST_COLUMNS), json.loads(ui.budgets_file.read_text())["budgets"]),
                ([{"Category": "food", "Monthly limit": "$500.50"}],
                 [{"category": "food", "monthly_limit": "500.50"}]))
    steps.finish()


def test_st08_spending_crosses_80_and_100_percent(ui, steps) -> None:
    """Budget status changes exactly at 80% and above 100% of the limit, counting only this month's expenses."""
    set_budgets(ui, food="100")
    ui.seed(txn("income", "3000.00", "salary", "Pay", "2026-05-01"),
            txn("expense", "500.00", "food", "Last month", "2026-04-30"))
    app = App(ui).open("transactions")
    plan = [("79.99", "$79.99", "$20.01", "On Track"), ("0.01", "$80.00", "$20.00", "Warning"),
            ("20.00", "$100.00", "$0.00", "Warning"), ("0.01", "$100.01", "-$0.01", "Over")]
    for step, (amount, spent, remaining, status) in enumerate(plan, start=1):
        app.go("transactions").add("expense", amount, "food", "Groceries", D(2026, 5, 10))
        app.go("dashboard")
        row = app.budget_row("food", *BUDGET_COLUMNS)
        steps.check(step, (row["Spent"], row["Remaining"], row["Status"]), (spent, remaining, status))
    steps.finish()


def test_st09_edit_moves_spending_between_months(ui, steps) -> None:
    """Moving an expense to another month by editing it changes both months' budget status."""
    set_budgets(ui, food="100")
    _, dinner, _ = ui.seed(txn("expense", "60.00", "food", "Base April", "2026-04-05"),
                           txn("expense", "30.00", "food", "Dinner", "2026-05-10"),
                           txn("expense", "55.00", "food", "Base May", "2026-05-02"))

    def by_month():
        return {r["Month"]: (r["Spent"], r["Status"]) for r in app.rows(*BUDGET_RANGE_COLUMNS)}

    app = App(ui).open().filter_on().set_range(D(2026, 4, 1), D(2026, 5, 31))
    heading = app.subheader("Budget status")
    steps.check_that(1, (heading, by_month()),
                     "whole months" in heading
                     and by_month() == {"2026-04": ("$60.00", "On Track"), "2026-05": ("$85.00", "Warning")},
                     "heading mentions whole months; April $60.00 On Track; May $85.00 Warning")
    app.go("transactions").choose(dinner.id).edit(dinner.id, date=D(2026, 4, 25))
    steps.check(2, app.success(), "Saved: 2026-04-25 · food · Dinner · -$30.00")
    app.go("dashboard")
    steps.check(3, by_month(), {"2026-04": ("$90.00", "Warning"), "2026-05": ("$55.00", "On Track")})
    app.filter_off()
    row = app.budget_row("food", *BUDGET_COLUMNS)
    steps.check(4, (app.subheader("Budget status"), row["Spent"], row["Status"]),
                ("Budget status (May 2026)", "$55.00", "On Track"))
    steps.finish()


# --- ST-10 to ST-16: recurring transactions and unreadable files ----------------------

def test_st10_monthly_rule_from_jan_31_across_leap_february(ui, steps) -> None:
    """A monthly rule on the 31st uses Feb 29 in a leap year and returns to the 31st afterwards."""
    ui.clock.set_today(D(2028, 1, 31))
    app = App(ui).open("recurring").create_rule("expense", "1200.00", "housing", "Rent", "monthly", D(2028, 1, 31))
    steps.check(1, (app.warning(), app.success()), (None, "Created: Rent, monthly on day 31. Added 1 transaction."))

    expected_dates = [D(2028, 1, 31)]
    for step, (today, new_date) in enumerate(
        [(D(2028, 2, 29), D(2028, 2, 29)), (D(2028, 3, 30), None), (D(2028, 3, 31), D(2028, 3, 31)),
         (D(2028, 4, 30), D(2028, 4, 30))], start=2):
        ui.clock.set_today(today)
        App(ui).open()
        if new_date:
            expected_dates.append(new_date)
        steps.check(step, stored_dates(ui), list(expected_dates))

    app.open("recurring")
    (rule_row,) = app.rows(*RULE_COLUMNS)
    rents = {(t.amount, t.category, t.description) for t in stored(ui)}
    steps.check(6, (stored_dates(ui), rents, rule_row["Schedule"], rule_row["Next"], rule_row["Status"]),
                (expected_dates, {(Decimal("1200.00"), "housing", "Rent")}, "Monthly on day 31", "2028-05-31",
                 "Active"))
    steps.finish()


@pytest.mark.xfail(strict=True, reason="DEF-1: the confirmation message lowercases the weekday ('weekly on friday')")
def test_st11_weekly_rule_catches_up_after_long_gap(ui, steps) -> None:
    """A weekly rule adds every missed week, once each, when the app is opened after ten weeks."""
    app = App(ui).open("recurring").create_rule("expense", "15.00", "food", "Lunch", "weekly", D(2026, 5, 15))
    steps.check(1, app.success(), "Created: Lunch, weekly on Friday. Added 1 transaction.")
    ui.clock.set_today(D(2026, 7, 24))
    app.open()
    steps.check(2, app.toasts(), ["Added 10 recurring transactions due by today."])
    fridays = [D(2026, 5, 15) + datetime.timedelta(weeks=n) for n in range(11)]
    steps.check(3, stored_dates(ui), fridays)
    app.open()
    steps.check(4, (app.toasts(), len(stored(ui))), ([], 11))
    steps.finish()


def test_st12_restarts_create_no_duplicates(ui, steps) -> None:
    """An unconfirmed rule is never saved, and repeated restarts never add a transaction twice."""
    app = App(ui).open("recurring").create_rule("expense", "1200.00", "housing", "Rent", "monthly", D(2026, 3, 1))
    steps.check(1, (app.warning(), ui.rules_file.exists(), ui.transactions_file.exists()),
                ("The start date is in the past. Creating this will add 3 transactions now, "
                 "dated 2026-03-01 to 2026-05-01.", False, False))
    app.open("recurring")
    steps.check(2, (stored_rules(ui), ui.transactions_file.exists(), app.has_button("confirm_rule")),
                ([], False, False))
    app.create_rule("expense", "1200.00", "housing", "Rent", "monthly", D(2026, 3, 1))
    label = app.button_label("confirm_rule")
    app.confirm_rule()
    steps.check(3, (label, app.success()),
                ("Create and add 3 transactions", "Created: Rent, monthly on day 1. Added 3 transactions."))

    before = (file_bytes(ui.transactions_file), file_bytes(ui.rules_file))
    toasts = []
    for _ in range(5):
        for page in ("dashboard", "transactions", "budgets", "recurring"):
            toasts += App(ui).open(page).toasts()
    after = (file_bytes(ui.transactions_file), file_bytes(ui.rules_file))
    steps.check(4, (toasts, stored_dates(ui), len(stored_rules(ui)), after == before),
                ([], [D(2026, 3, 1), D(2026, 4, 1), D(2026, 5, 1)], 1, True))
    steps.finish()


def test_st13_deleted_generated_transaction_does_not_return(ui, steps) -> None:
    """A deleted recurring transaction stays deleted through restarts and later generation."""
    confirmed_rule(ui, D(2026, 3, 1))
    april = next(t for t in stored(ui) if t.date == D(2026, 4, 1))
    app = App(ui).open("transactions").choose(april.id).delete(confirm=True)
    steps.check(1, app.success(), "Deleted: 2026-04-01 · housing · Rent · -$1,200.00")
    for _ in range(3):
        App(ui).open()
    steps.check(2, stored_dates(ui), [D(2026, 3, 1), D(2026, 5, 1)])
    ui.clock.set_today(D(2026, 6, 1))
    App(ui).open()
    steps.check(3, stored_dates(ui), [D(2026, 3, 1), D(2026, 5, 1), D(2026, 6, 1)])
    steps.finish()


def test_st14_cancelled_rule_adds_nothing_and_keeps_history(ui, steps) -> None:
    """Cancelling needs confirmation, stops the rule for good, and keeps the transactions it already added."""
    confirmed_rule(ui, D(2026, 4, 1))
    app = App(ui).open("recurring").cancel_rule(confirm=False)
    steps.check(1, (app.warning(), app.rows(*RULE_COLUMNS)[0]["Status"]),
                ("Tick the confirmation box to cancel.", "Active"))
    app.cancel_rule(confirm=True)
    steps.check(2, app.success(), "Cancelled: Rent. Existing transactions were kept.")
    row = app.rows(*RULE_COLUMNS)[0]
    steps.check(3, (row["Status"], row["Next"], app.subheader("Cancel a recurring transaction")),
                ("Cancelled 2026-05-15", "—", None))
    ui.clock.set_today(D(2026, 9, 1))
    App(ui).open()
    steps.check(4, stored_dates(ui), [D(2026, 4, 1), D(2026, 5, 1)])
    steps.finish()


def test_st15_recurring_expense_pushes_budget_to_over(ui, steps) -> None:
    """Weekly recurring expenses count toward the month's budget, and a new month starts fresh."""
    set_budgets(ui, food="100")
    ui.clock.set_today(D(2026, 5, 1))
    app = App(ui).open("recurring").create_rule("expense", "30.00", "food", "Meal kit", "weekly", D(2026, 5, 1))
    app.go("dashboard")
    row = app.budget_row("food", *BUDGET_COLUMNS)
    steps.check(1, (app.subheader("Budget status"), row["Spent"], row["Status"]),
                ("Budget status (May 2026)", "$30.00", "On Track"))
    for step, (today, heading, spent, status) in enumerate([
        (D(2026, 5, 8), "Budget status (May 2026)", "$60.00", "On Track"),
        (D(2026, 5, 15), "Budget status (May 2026)", "$90.00", "Warning"),
        (D(2026, 5, 22), "Budget status (May 2026)", "$120.00", "Over"),
        (D(2026, 6, 5), "Budget status (June 2026)", "$30.00", "On Track"),
    ], start=2):
        ui.clock.set_today(today)
        app.open()
        row = app.budget_row("food", *BUDGET_COLUMNS)
        steps.check(step, (app.subheader("Budget status"), row["Spent"], row["Status"]), (heading, spent, status))
    steps.finish()


def test_st16_unreadable_data_file_stops_app_and_is_left_unchanged(ui, steps) -> None:
    """Every page refuses to run on an unreadable data file, explains why, and writes nothing."""
    bad_files = [
        (ui.transactions_file, "{not json"),
        (ui.transactions_file, '{"schema_version": 99, "transactions": []}'),
        (ui.budgets_file, '{"schema_version": 1, "budgets": [{"category": "food", "monthly_limit": "-1"}]}'),
        (ui.rules_file, '{"schema_version": 1, "recurring_rules": [{"id": "broken"}]}'),
    ]
    for step, (path, content) in enumerate(bad_files, start=1):
        for leftover in ui.data_dir.iterdir():
            leftover.unlink()
        path.write_text(content)
        results = {}
        for page in ("dashboard", "transactions", "budgets", "recurring"):
            at = App(ui).open(page).at
            error = at.error[0].value if at.error else None
            results[page] = (bool(error) and error.startswith(LOAD_ERROR), len(at.title) == 0)
        unchanged = path.read_text() == content
        files = sorted(p.name for p in ui.data_dir.iterdir())
        steps.check(step, (results, unchanged, files),
                    ({page: (True, True) for page in results}, True, [path.name]))
    steps.finish()
