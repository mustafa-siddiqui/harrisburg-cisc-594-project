"""System tests for the Transactions page (F1, F2, F4, F5, F6, F14).

Each test drives the real Streamlit app through AppTest, against a
temporary data folder and a fixed date (see conftest.UiHarness).
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.domain.transaction import TransactionType
from tests.conftest import txn


def fill_add_form(at, *, type="expense", amount="42.50", category="food", description="Groceries", date=None):
    at.selectbox(key="add_type").set_value(type)
    at.text_input(key="add_amount").input(amount)
    at.selectbox(key="add_category").set_value(category)
    at.text_input(key="add_description").input(description)
    if date is not None:
        at.date_input(key="add_date").set_value(date)
    at.button[0].click()  # the form's submit button
    return at.run()


class TestAdd:
    def test_empty_store_shows_empty_state(self, ui) -> None:
        at = ui.open("transactions")
        assert not at.exception
        assert at.info[0].value == "No transactions yet."

    def test_date_defaults_to_today(self, ui) -> None:
        at = ui.open("transactions")
        assert at.date_input(key="add_date").value == ui.clock.today()

    def test_add_expense_saves_and_lists_it(self, ui) -> None:
        at = fill_add_form(ui.open("transactions"))
        assert not at.exception and not at.error
        assert at.success[0].value == "Added: 2026-05-15 · food · Groceries · -$42.50"

        stored = ui.stored().list_all()
        assert len(stored) == 1
        assert stored[0].type is TransactionType.EXPENSE
        assert stored[0].amount == Decimal("42.50")
        assert stored[0].date == datetime.date(2026, 5, 15)

        table = at.dataframe[0].value
        assert list(table["Amount"]) == ["-$42.50"]

    def test_add_income_with_chosen_date(self, ui) -> None:
        at = fill_add_form(
            ui.open("transactions"),
            type="income",
            amount="2500",
            category="salary",
            description="Paycheck",
            date=datetime.date(2026, 4, 30),
        )
        assert at.success[0].value == "Added: 2026-04-30 · salary · Paycheck · $2,500.00"
        assert ui.stored().list_all()[0].type is TransactionType.INCOME

    @pytest.mark.parametrize(
        "amount, description, expected_error",
        [
            ("", "Groceries", "Amount: must not be empty"),
            ("abc", "Groceries", "Amount: not a valid decimal"),
            ("0", "Groceries", "Amount: must be greater than zero"),
            ("-5", "Groceries", "Amount: must be greater than zero"),
            ("10.999", "Groceries", "Amount: must have at most 2 decimal places"),
            ("10.00", "   ", "Description: must not be empty"),
        ],
    )
    def test_invalid_input_shows_error_and_saves_nothing(self, ui, amount, description, expected_error) -> None:
        at = fill_add_form(ui.open("transactions"), amount=amount, description=description)
        assert not at.exception
        assert at.error[0].value.startswith(expected_error)
        assert not at.success
        assert ui.stored().list_all() == []

    def test_list_is_newest_first(self, ui) -> None:
        ui.seed(
            txn("expense", "1.00", "food", "older", "2026-01-01"),
            txn("expense", "2.00", "food", "newer", "2026-03-01"),
        )
        table = ui.open("transactions").dataframe[0].value
        assert list(table["Description"]) == ["newer", "older"]


class TestDelete:
    def test_delete_requires_confirmation(self, ui) -> None:
        ui.seed(txn("expense", "5.00", "food", "Coffee", "2026-05-01"))
        at = ui.open("transactions")
        at.button(key="delete_button").click().run()
        assert at.warning[0].value == "Tick the confirmation box to delete."
        assert len(ui.stored().list_all()) == 1

    def test_confirmed_delete_removes_from_disk(self, ui) -> None:
        keep, remove = ui.seed(
            txn("expense", "5.00", "food", "Keep", "2026-05-01"),
            txn("expense", "7.00", "food", "Remove", "2026-05-02"),
        )
        at = ui.open("transactions")
        at.selectbox(key="delete_choice").set_value(str(remove.id))
        at.checkbox(key="delete_confirm").check()
        at.button(key="delete_button").click().run()

        assert at.success[0].value == "Deleted: 2026-05-02 · food · Remove · -$7.00"
        assert [t.id for t in ui.stored().list_all()] == [keep.id]

    def test_delete_survives_restart(self, ui) -> None:
        (only,) = ui.seed(txn("expense", "5.00", "food", "Coffee", "2026-05-01"))
        at = ui.open("transactions")
        at.selectbox(key="delete_choice").set_value(str(only.id))
        at.checkbox(key="delete_confirm").check()
        at.button(key="delete_button").click().run()

        reopened = ui.open("transactions")
        assert reopened.info[0].value == "No transactions yet."


class TestPersistenceAndErrors:
    def test_saved_transactions_appear_after_restart(self, ui) -> None:
        fill_add_form(ui.open("transactions"))
        table = ui.open("transactions").dataframe[0].value
        assert list(table["Description"]) == ["Groceries"]

    @pytest.mark.parametrize("page", ["dashboard", "transactions"])
    @pytest.mark.parametrize(
        "content",
        ["{not json", '{"schema_version": 99, "transactions": []}'],
        ids=["malformed", "unknown-schema"],
    )
    def test_unreadable_file_shows_error_and_is_left_unchanged(self, ui, page, content) -> None:
        ui.transactions_file.write_text(content, encoding="utf-8")
        at = ui.open(page)
        assert not at.exception
        assert at.error[0].value.startswith("Your data could not be loaded")
        assert not at.text_input  # the page stopped before showing any form
        assert ui.transactions_file.read_text(encoding="utf-8") == content


class TestV0DataFile:
    """ST-04: a data file written by v0 opens in v1 with nothing lost (F5, R2)."""

    FIXTURE = Path(__file__).parent / "fixtures" / "v0_transactions.json"

    def test_v0_file_opens_and_lists_every_transaction(self, ui) -> None:
        ui.transactions_file.write_bytes(self.FIXTURE.read_bytes())
        at = ui.open("transactions")
        assert not at.exception and not at.error
        table = at.dataframe[0].value
        assert len(table) == 4
        assert "-$999,999,999,999.99" in list(table["Amount"])

    def test_adding_after_opening_v0_file_upgrades_it_and_keeps_old_rows(self, ui) -> None:
        ui.transactions_file.write_bytes(self.FIXTURE.read_bytes())
        fill_add_form(ui.open("transactions"))
        on_disk = json.loads(ui.transactions_file.read_text())
        assert on_disk["schema_version"] == 2
        assert len(on_disk["transactions"]) == 5
