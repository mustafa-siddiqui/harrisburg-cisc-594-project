"""System tests for the sidebar date-range filter (ST-06, F13)."""

from __future__ import annotations

import datetime

from tests.ui_harness import SPENDING_COLUMNS, TRENDS_COLUMNS, metric, table, txn

D = datetime.date


def seed(ui_harness) -> None:
    # The fixed "today" is 2026-05-15.
    ui_harness.seed(
        txn("expense", "10.00", "food", "April 30", "2026-04-30"),
        txn("expense", "20.00", "food", "May 1", "2026-05-01"),
        txn("income", "500.00", "salary", "May 15", "2026-05-15"),
        txn("expense", "30.00", "housing", "May 31", "2026-05-31"),
        txn("expense", "40.00", "housing", "June 1", "2026-06-01"),
    )


def set_filter(at, start, end):
    at.checkbox(key="filter_on").check().run()
    at.date_input(key="filter_start").set_value(start)
    at.date_input(key="filter_end").set_value(end)
    return at.run()


def test_filter_is_off_by_default(ui_harness) -> None:
    seed(ui_harness)
    at = ui_harness.open("transactions")
    assert at.checkbox(key="filter_on").value is False
    assert at.subheader[1].value == "All transactions (5)"


def test_defaults_to_this_month_so_far(ui_harness) -> None:
    at = ui_harness.open()
    at.checkbox(key="filter_on").check().run()
    assert at.date_input(key="filter_start").value == D(2026, 5, 1)
    assert at.date_input(key="filter_end").value == D(2026, 5, 15)


def test_transactions_list_includes_both_boundary_days(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open("transactions"), D(2026, 5, 1), D(2026, 5, 31))
    assert at.subheader[1].value == "Transactions, 2026-05-01 to 2026-05-31 (3 of 5)"
    assert sorted(at.dataframe[0].value["Description"]) == ["May 1", "May 15", "May 31"]


def test_dashboard_uses_the_range_but_balance_stays_all_time(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open(), D(2026, 5, 1), D(2026, 5, 31))
    assert metric(at, "Balance (all time)").value == "$400.00"
    assert metric(at, "Income (selected period)").value == "$500.00"
    assert metric(at, "Expenses (selected period)").value == "$50.00"
    assert metric(at, "Net (selected period)").value == "$450.00"
    assert table(at, *SPENDING_COLUMNS).to_dict("records") == [
        {"Category": "housing", "Spent": "$30.00"},
        {"Category": "food", "Spent": "$20.00"},
    ]
    assert list(table(at, *TRENDS_COLUMNS)["Month"]) == ["2026-05"]


def test_filter_stays_on_when_switching_pages(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open(), D(2026, 4, 30), D(2026, 4, 30))
    at.switch_page("src/ui/views/transactions.py").run()
    assert at.checkbox(key="filter_on").value is True
    assert list(at.dataframe[0].value["Description"]) == ["April 30"]


def test_range_with_nothing_in_it(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open("transactions"), D(2027, 1, 1), D(2027, 1, 31))
    assert at.info[0].value == "No transactions in the selected date range."
    dash = set_filter(ui_harness.open(), D(2027, 1, 1), D(2027, 1, 31))
    assert "No transactions in this period." in [c.value for c in dash.caption]


def test_reversed_range_shows_error_and_falls_back_to_all_dates(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open("transactions"), D(2026, 5, 31), D(2026, 5, 1))
    assert at.sidebar.error[0].value.startswith("'From' must be on or before 'To'")
    assert at.subheader[1].value == "All transactions (5)"


def test_turning_the_filter_off_shows_everything_again(ui_harness) -> None:
    seed(ui_harness)
    at = set_filter(ui_harness.open("transactions"), D(2026, 5, 1), D(2026, 5, 1))
    at.checkbox(key="filter_on").uncheck().run()
    assert at.subheader[1].value == "All transactions (5)"
