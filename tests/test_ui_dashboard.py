"""UI tests for the Dashboard page (F2, F3, F8, F14, F16)."""

from __future__ import annotations

import datetime

from tests.ui_harness import SPENDING_COLUMNS, TRENDS_COLUMNS, metric, table, txn


def test_empty_store_shows_empty_state(ui_harness) -> None:
    at = ui_harness.open()
    assert not at.exception
    assert at.title[0].value == "Dashboard"
    assert at.info[0].value.startswith("No transactions yet")


def seed_two_months(ui_harness) -> None:
    # The fixed "today" is 2026-05-15.
    ui_harness.seed(
        txn("income", "3000.00", "salary", "April pay", "2026-04-30"),
        txn("expense", "1200.00", "housing", "April rent", "2026-04-01"),
        txn("income", "3000.00", "salary", "May pay", "2026-05-01"),
        txn("expense", "1200.00", "housing", "May rent", "2026-05-01"),
        txn("expense", "80.25", "food", "Groceries", "2026-05-03"),
        txn("expense", "19.75", "food", "Lunch", "2026-05-10"),
    )


def test_balance_is_all_time(ui_harness) -> None:
    seed_two_months(ui_harness)
    at = ui_harness.open()
    assert metric(at, "Balance (all time)").value == "$3,500.00"


def test_this_month_uses_the_clock(ui_harness) -> None:
    seed_two_months(ui_harness)
    at = ui_harness.open()
    assert at.subheader[0].value == "This month (May 2026)"
    assert metric(at, "Income").value == "$3,000.00"
    assert metric(at, "Expenses").value == "$1,300.00"
    assert metric(at, "Net").value == "$1,700.00"


def test_this_month_follows_a_different_date(ui_harness) -> None:
    seed_two_months(ui_harness)
    ui_harness.clock.set_today(ui_harness.clock.today().replace(month=4))
    at = ui_harness.open()
    assert metric(at, "Expenses").value == "$1,200.00"


def test_spending_by_category(ui_harness) -> None:
    seed_two_months(ui_harness)
    at = ui_harness.open()
    highest = metric(at, "Highest spending category")
    assert highest.value == "housing"
    rows = table(at, *SPENDING_COLUMNS)
    assert rows.to_dict("records") == [
        {"Category": "housing", "Spent": "$2,400.00"},
        {"Category": "food", "Spent": "$100.00"},
    ]


def test_monthly_trends_are_chronological(ui_harness) -> None:
    seed_two_months(ui_harness)
    rows = table(ui_harness.open(), *TRENDS_COLUMNS)
    assert rows.to_dict("records") == [
        {"Month": "2026-04", "Income": "$3,000.00", "Expenses": "$1,200.00", "Net": "$1,800.00"},
        {"Month": "2026-05", "Income": "$3,000.00", "Expenses": "$1,300.00", "Net": "$1,700.00"},
    ]


def test_income_only_has_no_category_breakdown(ui_harness) -> None:
    ui_harness.seed(txn("income", "100.00", "freelance", "Gig", "2026-05-02"))
    at = ui_harness.open()
    assert metric(at, "Balance (all time)").value == "$100.00"
    assert "No expenses recorded yet." in [c.value for c in at.caption]


def test_navigation_reaches_transactions_page(ui_harness) -> None:
    at = ui_harness.open("transactions")
    assert not at.exception
    assert at.title[0].value == "Transactions"


# --- Unusual transactions (F16) ---

UNUSUAL_COLUMNS = ("Date", "Category", "Description", "Amount", "Why")


def seed_with_outlier(ui_harness) -> None:
    ui_harness.seed(*[txn("expense", a, "food", "Lunch", f"2026-04-0{i + 1}")
                      for i, a in enumerate(["10", "12", "14", "16", "18"])],
                    txn("expense", "60", "food", "Steakhouse", "2026-05-02"))


def test_unusual_transactions_table(ui_harness) -> None:
    """The 60 steakhouse bill against lunches around 14 is listed with its reason."""
    seed_with_outlier(ui_harness)
    at = ui_harness.open()
    assert not at.exception
    assert "Unusual transactions (all time)" in [s.value for s in at.subheader]
    assert table(at, *UNUSUAL_COLUMNS).to_dict("records") == [
        {"Date": "2026-05-02", "Category": "food", "Description": "Steakhouse", "Amount": "$60.00",
         "Why": "4.3× your typical food expense ($14.00)"},
    ]


def test_unusual_transactions_follow_the_date_filter(ui_harness) -> None:
    """A range that excludes the outlier shows nothing unusual."""
    seed_with_outlier(ui_harness)
    at = ui_harness.open()
    at = at.checkbox(key="filter_on").check().run()
    at.date_input(key="filter_start").set_value(datetime.date(2026, 4, 1))
    at.date_input(key="filter_end").set_value(datetime.date(2026, 4, 30))
    at = at.run()
    assert "Unusual transactions (2026-04-01 to 2026-04-30)" in [s.value for s in at.subheader]
    assert "Nothing unusual found." in [c.value for c in at.caption]


def test_nothing_unusual(ui_harness) -> None:
    """Ordinary spending shows the empty message."""
    seed_two_months(ui_harness)
    at = ui_harness.open()
    assert "Nothing unusual found." in [c.value for c in at.caption]
