"""UI tests for the Dashboard page (F2, F3, F8, F14, F15)."""

from __future__ import annotations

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


# --- Month-end forecast (F15); today is 2026-05-15 ---

FORECAST_COLUMNS = ("Category", "Spent so far", "Forecast", "Limit")


def test_forecast_needs_two_earlier_months(ui_harness) -> None:
    """Data from April covers one earlier month, so there is no forecast yet."""
    seed_two_months(ui_harness)
    at = ui_harness.open()
    assert not at.exception
    assert ("Not enough data for a forecast yet: it needs 2 complete earlier months of transactions."
            in [c.value for c in at.caption])


def test_forecast_table_and_warning(ui_harness) -> None:
    """Food: 300 spent + the usual 200 after the 15th = 500, over a 450 budget; rent is not projected twice."""
    rows = []
    for month in ("02", "03", "04"):
        rows += [txn("expense", "1200", "housing", "Rent", f"2026-{month}-01"),
                 txn("expense", "200", "food", "Groceries", f"2026-{month}-20")]
    rows += [txn("expense", "1200", "housing", "Rent", "2026-05-01"),
             txn("expense", "300", "food", "Groceries", "2026-05-05")]
    ui_harness.seed(*rows)
    ui_harness.budgets_file.write_text('{"schema_version": 1, "budgets": ['
                                       '{"category": "food", "monthly_limit": "450.00"},'
                                       '{"category": "housing", "monthly_limit": "1200.00"}]}')
    at = ui_harness.open()
    assert not at.exception
    assert "Month-end forecast (May 2026)" in [s.value for s in at.subheader]
    assert table(at, *FORECAST_COLUMNS).to_dict("records") == [
        {"Category": "food", "Spent so far": "$300.00", "Forecast": "$500.00", "Limit": "$450.00"},
        {"Category": "housing", "Spent so far": "$1,200.00", "Forecast": "$1,200.00", "Limit": "$1,200.00"},
    ]
    assert [w.value for w in at.warning] == [
        "food is on course to go over its budget: $500.00 forecast against a $450.00 limit."]
    assert ("Spending so far this month, plus what you usually spent in the rest of the month in "
            "Feb 2026, Mar 2026, Apr 2026." in [c.value for c in at.caption])


def test_forecast_ignores_the_date_filter(ui_harness) -> None:
    """The forecast stays on the current month when a date range is selected."""
    seed_two_months(ui_harness)
    at = ui_harness.open()
    at = at.checkbox(key="filter_on").check().run()
    assert any(s.value.startswith("Selected period") for s in at.subheader)
    assert "Month-end forecast (May 2026)" in [s.value for s in at.subheader]
