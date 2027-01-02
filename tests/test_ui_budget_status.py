"""UI tests for budget status on the dashboard (F10)."""

from __future__ import annotations

import datetime

from decimal import Decimal

from src.domain.budget import Budget
from src.repository.json_budget_repository import JsonBudgetRepository
from tests.ui_harness import BUDGET_COLUMNS, BUDGET_RANGE_COLUMNS, table, txn

D = datetime.date


def set_budgets(ui_harness, **limits: str) -> None:
    repo = JsonBudgetRepository(ui_harness.budgets_file)
    for category, limit in limits.items():
        repo.set(Budget(category, Decimal(limit)))
    repo.save()


def status_rows(at, columns=BUDGET_COLUMNS):
    return table(at, *columns).to_dict("records")


def test_spending_crosses_80_and_100_percent(ui_harness) -> None:
    """A $100 food budget moves from On Track to Warning at 80% and to Over above 100%."""
    set_budgets(ui_harness, food="100")
    steps = [("79.99", "On Track", "$20.01"), ("0.01", "Warning", "$20.00"),
             ("20.00", "Warning", "$0.00"), ("0.01", "Over", "-$0.01")]
    for amount, expected, remaining in steps:
        ui_harness.seed(txn("expense", amount, "food", "Groceries", "2026-05-10"))
        (row,) = status_rows(ui_harness.open())
        assert (row["Status"], row["Remaining"]) == (expected, remaining), amount


def test_table_lists_budgets_and_unbudgeted_spending(ui_harness) -> None:
    set_budgets(ui_harness, food="100", housing="1200")
    ui_harness.seed(
        txn("expense", "85.00", "food", "Groceries", "2026-05-03"),
        txn("expense", "30.00", "entertainment", "Movie", "2026-05-04"),
        txn("income", "3000.00", "salary", "Pay", "2026-05-01"),
        txn("expense", "500.00", "food", "Last month", "2026-04-30"),
    )
    assert status_rows(ui_harness.open()) == [
        {"Category": "food", "Limit": "$100.00", "Spent": "$85.00", "Remaining": "$15.00", "Status": "Warning"},
        {"Category": "housing", "Limit": "$1,200.00", "Spent": "$0.00", "Remaining": "$1,200.00", "Status": "On Track"},
        {"Category": "entertainment", "Limit": "—", "Spent": "$30.00", "Remaining": "—", "Status": "No budget"},
    ]


def test_heading_names_the_current_month(ui_harness) -> None:
    ui_harness.seed(txn("expense", "1.00", "food", "x", "2026-05-01"))
    at = ui_harness.open()
    assert "Budget status (May 2026)" in [s.value for s in at.subheader]


def test_no_budgets_and_no_spending_this_month(ui_harness) -> None:
    ui_harness.seed(txn("income", "10.00", "salary", "x", "2026-05-01"))
    at = ui_harness.open()
    assert "No budgets set and no spending to show. Add a budget on the Budgets page." in [c.value for c in at.caption]


def test_edit_moves_spending_to_another_month(ui_harness) -> None:
    """Moving an expense to another month changes both months' statuses (F10, F12)."""
    set_budgets(ui_harness, food="100")
    ui_harness.seed(txn("expense", "60.00", "food", "Base April", "2026-04-05"))
    (moved,) = ui_harness.seed(txn("expense", "30.00", "food", "Dinner", "2026-05-10"))
    ui_harness.seed(txn("expense", "55.00", "food", "Base May", "2026-05-02"))

    def by_month(at):
        rows = status_rows(at, BUDGET_RANGE_COLUMNS)
        return {r["Month"]: r["Status"] for r in rows}

    at = ui_harness.open()
    at.checkbox(key="filter_on").check().run()
    at.date_input(key="filter_start").set_value(D(2026, 4, 1))
    at.date_input(key="filter_end").set_value(D(2026, 5, 31)).run()
    assert by_month(at) == {"2026-04": "On Track", "2026-05": "Warning"}  # $60 and $85

    at.switch_page("src/ui/views/transactions.py").run()
    sid = str(moved.id)
    at.selectbox(key="manage_choice").set_value(sid).run()
    at.date_input(key=f"edit_date_{sid}").set_value(D(2026, 4, 25))
    next(b for b in at.button if b.label == "Save changes").click().run()
    assert not at.error

    at.switch_page("src/ui/views/dashboard.py").run()
    assert by_month(at) == {"2026-04": "Warning", "2026-05": "On Track"}  # $90 and $55


def test_range_status_shows_whole_months(ui_harness) -> None:
    """A range covering two days of May still uses all of May's spending."""
    set_budgets(ui_harness, food="100")
    ui_harness.seed(
        txn("expense", "90.00", "food", "Early May", "2026-05-01"),
        txn("expense", "5.00", "food", "Late May", "2026-05-30"),
    )
    at = ui_harness.open()
    at.checkbox(key="filter_on").check().run()
    at.date_input(key="filter_start").set_value(D(2026, 5, 30))
    at.date_input(key="filter_end").set_value(D(2026, 5, 31)).run()
    (row,) = status_rows(at, BUDGET_RANGE_COLUMNS)
    assert (row["Month"], row["Spent"], row["Status"]) == ("2026-05", "$95.00", "Warning")
    assert "Budgets are monthly, so each month the range touches is shown in full." in [c.value for c in at.caption]
