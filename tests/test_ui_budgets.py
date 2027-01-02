"""UI tests for the Budgets page (F9, F18)."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from src.repository.json_budget_repository import JsonBudgetRepository
from tests.ui_harness import table, txn


def set_budget(at, category: str, limit: str):
    at.selectbox(key="budget_category").set_value(category)
    at.text_input(key="budget_limit").input(limit)
    next(b for b in at.button if b.label == "Save budget").click()
    return at.run()


def stored(ui_harness) -> dict:
    repo = JsonBudgetRepository(ui_harness.budgets_file)
    repo.load()
    return {b.category: b.monthly_limit for b in repo.list_all()}


def test_empty_state(ui_harness) -> None:
    at = ui_harness.open("budgets")
    assert not at.exception
    assert at.info[0].value == "No budgets yet."


def test_create_budget(ui_harness) -> None:
    at = set_budget(ui_harness.open("budgets"), "food", "450")
    assert at.success[0].value == "Added budget: food, $450.00 per month"
    assert stored(ui_harness) == {"food": Decimal("450")}
    assert at.dataframe[0].value.to_dict("records") == [{"Category": "food", "Monthly limit": "$450.00"}]


def test_form_keeps_values_after_an_error(ui_harness) -> None:
    """A failed save leaves the chosen category and the typed limit."""
    at = set_budget(ui_harness.open("budgets"), "food", "0")
    assert at.error[0].value == "Monthly limit: must be greater than zero"
    assert (at.selectbox(key="budget_category").value, at.text_input(key="budget_limit").value) == ("food", "0")


def test_form_is_cleared_after_a_successful_save(ui_harness) -> None:
    """A successful save returns the category and limit to their defaults."""
    at = set_budget(ui_harness.open("budgets"), "food", "450")
    assert at.success[0].value == "Added budget: food, $450.00 per month"
    assert (at.selectbox(key="budget_category").value, at.text_input(key="budget_limit").value) == ("salary", "")


def test_replace_budget(ui_harness) -> None:
    set_budget(ui_harness.open("budgets"), "food", "450")
    at = ui_harness.open("budgets")
    labels = at.selectbox(key="budget_category").options
    assert "food (now $450.00)" in labels
    at = set_budget(at, "food", "500.50")
    assert at.success[0].value == "Updated budget: food, $500.50 per month"
    assert stored(ui_harness) == {"food": Decimal("500.50")}


def test_remove_budget(ui_harness) -> None:
    set_budget(ui_harness.open("budgets"), "food", "450")
    set_budget(ui_harness.open("budgets"), "housing", "1200")
    at = ui_harness.open("budgets")
    at.selectbox(key="remove_choice").set_value("food")
    at.button(key="remove_button").click().run()
    assert at.success[0].value == "Removed budget: food"
    assert stored(ui_harness) == {"housing": Decimal("1200")}


@pytest.mark.parametrize(
    "limit, expected",
    [
        ("", "Monthly limit: must not be empty"),
        ("0", "Monthly limit: must be greater than zero"),
        ("-1", "Monthly limit: must be greater than zero"),
        ("12.345", "Monthly limit: must have at most 2 decimal places"),
    ],
)
def test_invalid_limit_shows_error_and_saves_nothing(ui_harness, limit, expected) -> None:
    at = set_budget(ui_harness.open("budgets"), "food", limit)
    assert at.error[0].value.startswith(expected)
    assert not ui_harness.budgets_file.exists()


def test_budgets_survive_restart(ui_harness) -> None:
    set_budget(ui_harness.open("budgets"), "utilities", "150")
    at = ui_harness.open("budgets")
    assert list(at.dataframe[0].value["Category"]) == ["utilities"]


def test_unreadable_budgets_file_stops_the_app_and_is_left_unchanged(ui_harness) -> None:
    content = json.dumps({"schema_version": 1, "budgets": [{"category": "food", "monthly_limit": "-1"}]})
    ui_harness.budgets_file.write_text(content)
    at = ui_harness.open("budgets")
    assert at.error[0].value.startswith("Your data could not be loaded")
    assert ui_harness.budgets_file.read_text() == content


# --- Recommendations (F18); today is 2026-05-15, so Feb to Apr 2026 are used ---

REC_COLUMNS = ("Category", "Recommended", "Current limit", "Feb 2026", "Mar 2026", "Apr 2026")


def seed_three_months(ui_harness) -> None:
    ui_harness.seed(
        txn("income", "3000", "salary", "Pay", "2026-02-01"),
        txn("expense", "300", "food", "Groceries", "2026-02-10"),
        txn("expense", "412.50", "food", "Groceries", "2026-03-10"),
        txn("expense", "351.20", "food", "Groceries", "2026-04-10"),
        txn("expense", "900", "healthcare", "Surgery", "2026-03-15"),
    )


def test_recommendations_need_three_months_of_history(ui_harness) -> None:
    """With data starting after 1 February, no recommendations are shown."""
    ui_harness.seed(txn("expense", "50", "food", "Lunch", "2026-04-02"))
    at = ui_harness.open("budgets")
    assert not at.exception
    assert ("Recommendations need your spending from February 1, 2026 onwards (the last 3 complete months)."
            in [i.value for i in at.info])


def test_recommendations_table(ui_harness) -> None:
    """Food gets the median 351.20 rounded up to 360; one-off healthcare gets none."""
    seed_three_months(ui_harness)
    at = ui_harness.open("budgets")
    assert not at.exception
    assert table(at, *REC_COLUMNS).to_dict("records") == [
        {"Category": "food", "Recommended": "$360.00", "Current limit": "—",
         "Feb 2026": "$300.00", "Mar 2026": "$412.50", "Apr 2026": "$351.20"},
    ]


def test_use_recommendation_fills_the_form_without_saving(ui_harness) -> None:
    """The button fills the form; nothing is saved until Save budget is pressed."""
    seed_three_months(ui_harness)
    at = ui_harness.open("budgets")
    at.selectbox(key="rec_choice").set_value("food")
    at = at.button(key="use_rec").click().run()
    assert (at.selectbox(key="budget_category").value, at.text_input(key="budget_limit").value) == ("food", "360.00")
    assert stored(ui_harness) == {}
    at = next(b for b in at.button if b.label == "Save budget").click().run()
    assert at.success[0].value == "Added budget: food, $360.00 per month"
    assert stored(ui_harness) == {"food": Decimal("360.00")}
    assert table(at, *REC_COLUMNS)["Current limit"].tolist() == ["$360.00"]


def test_no_regular_spending_message(ui_harness) -> None:
    """Enough history but no category with spending in 2 of the 3 months."""
    ui_harness.seed(txn("expense", "900", "healthcare", "Surgery", "2026-02-01"))
    at = ui_harness.open("budgets")
    assert "No category had spending in at least 2 of Feb 2026, Mar 2026, Apr 2026." in [i.value for i in at.info]
