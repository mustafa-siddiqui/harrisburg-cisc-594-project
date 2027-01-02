"""System tests for the Budgets page (ST-07, F9)."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from src.repository.json_budget_repository import JsonBudgetRepository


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
    """DEF-2: a failed save leaves the chosen category and the typed limit."""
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
