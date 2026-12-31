"""System tests for the Dashboard page (F2, F3, F8, F14)."""

from __future__ import annotations

from tests.ui_harness import SPENDING_COLUMNS, TRENDS_COLUMNS, metric, table, txn


def test_empty_store_shows_empty_state(ui) -> None:
    at = ui.open()
    assert not at.exception
    assert at.title[0].value == "Dashboard"
    assert at.info[0].value.startswith("No transactions yet")


def seed_two_months(ui) -> None:
    # The fixed "today" is 2026-05-15.
    ui.seed(
        txn("income", "3000.00", "salary", "April pay", "2026-04-30"),
        txn("expense", "1200.00", "housing", "April rent", "2026-04-01"),
        txn("income", "3000.00", "salary", "May pay", "2026-05-01"),
        txn("expense", "1200.00", "housing", "May rent", "2026-05-01"),
        txn("expense", "80.25", "food", "Groceries", "2026-05-03"),
        txn("expense", "19.75", "food", "Lunch", "2026-05-10"),
    )


def test_balance_is_all_time(ui) -> None:
    seed_two_months(ui)
    at = ui.open()
    assert metric(at, "Balance (all time)").value == "$3,500.00"


def test_this_month_uses_the_clock(ui) -> None:
    seed_two_months(ui)
    at = ui.open()
    assert at.subheader[0].value == "This month (May 2026)"
    assert metric(at, "Income").value == "$3,000.00"
    assert metric(at, "Expenses").value == "$1,300.00"
    assert metric(at, "Net").value == "$1,700.00"


def test_this_month_follows_a_different_date(ui) -> None:
    seed_two_months(ui)
    ui.clock.set_today(ui.clock.today().replace(month=4))
    at = ui.open()
    assert metric(at, "Expenses").value == "$1,200.00"


def test_spending_by_category(ui) -> None:
    seed_two_months(ui)
    at = ui.open()
    highest = metric(at, "Highest spending category")
    assert highest.value == "housing"
    rows = table(at, *SPENDING_COLUMNS)
    assert rows.to_dict("records") == [
        {"Category": "housing", "Spent": "$2,400.00"},
        {"Category": "food", "Spent": "$100.00"},
    ]


def test_monthly_trends_are_chronological(ui) -> None:
    seed_two_months(ui)
    rows = table(ui.open(), *TRENDS_COLUMNS)
    assert rows.to_dict("records") == [
        {"Month": "2026-04", "Income": "$3,000.00", "Expenses": "$1,200.00", "Net": "$1,800.00"},
        {"Month": "2026-05", "Income": "$3,000.00", "Expenses": "$1,300.00", "Net": "$1,700.00"},
    ]


def test_income_only_has_no_category_breakdown(ui) -> None:
    ui.seed(txn("income", "100.00", "freelance", "Gig", "2026-05-02"))
    at = ui.open()
    assert metric(at, "Balance (all time)").value == "$100.00"
    assert "No expenses recorded yet." in [c.value for c in at.caption]


def test_navigation_reaches_transactions_page(ui) -> None:
    at = ui.open("transactions")
    assert not at.exception
    assert at.title[0].value == "Transactions"
