"""System tests for the Transactions page (F1, F2, F4, F5, F6, F14).

Each test drives the real Streamlit app through AppTest, against a
temporary data folder and a fixed date (see tests.ui_harness.UiHarness).
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.domain.transaction import TransactionType
from tests.ui_harness import metric, txn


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
    def test_empty_store_shows_empty_state(self, ui_harness) -> None:
        at = ui_harness.open("transactions")
        assert not at.exception
        assert at.info[0].value == "No transactions yet."

    def test_date_defaults_to_today(self, ui_harness) -> None:
        at = ui_harness.open("transactions")
        assert at.date_input(key="add_date").value == ui_harness.clock.today()

    def test_add_expense_saves_and_lists_it(self, ui_harness) -> None:
        at = fill_add_form(ui_harness.open("transactions"))
        assert not at.exception and not at.error
        assert at.success[0].value == "Added: 2026-05-15 · food · Groceries · -$42.50"

        stored = ui_harness.stored().list_all()
        assert len(stored) == 1
        assert stored[0].type is TransactionType.EXPENSE
        assert stored[0].amount == Decimal("42.50")
        assert stored[0].date == datetime.date(2026, 5, 15)

        table = at.dataframe[0].value
        assert list(table["Amount"]) == ["-$42.50"]

    def test_add_income_with_chosen_date(self, ui_harness) -> None:
        at = fill_add_form(
            ui_harness.open("transactions"),
            type="income",
            amount="2500",
            category="salary",
            description="Paycheck",
            date=datetime.date(2026, 4, 30),
        )
        assert at.success[0].value == "Added: 2026-04-30 · salary · Paycheck · $2,500.00"
        assert ui_harness.stored().list_all()[0].type is TransactionType.INCOME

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
    def test_invalid_input_shows_error_and_saves_nothing(self, ui_harness, amount, description, expected_error) -> None:
        at = fill_add_form(ui_harness.open("transactions"), amount=amount, description=description)
        assert not at.exception
        assert at.error[0].value == expected_error
        assert not at.success
        assert ui_harness.stored().list_all() == []

    def test_list_is_newest_first(self, ui_harness) -> None:
        ui_harness.seed(
            txn("expense", "1.00", "food", "older", "2026-01-01"),
            txn("expense", "2.00", "food", "newer", "2026-03-01"),
        )
        table = ui_harness.open("transactions").dataframe[0].value
        assert list(table["Description"]) == ["newer", "older"]

    def test_form_keeps_values_after_an_error(self, ui_harness) -> None:
        """DEF-2: a failed add leaves what the user typed, so only the bad field needs fixing."""
        at = fill_add_form(ui_harness.open("transactions"), type="income", amount="abc", category="salary",
                           description="Paycheck", date=datetime.date(2026, 4, 30))
        assert at.error[0].value == "Amount: not a valid decimal"
        assert (at.selectbox(key="add_type").value, at.text_input(key="add_amount").value,
                at.selectbox(key="add_category").value, at.text_input(key="add_description").value,
                at.date_input(key="add_date").value) == (
            "income", "abc", "salary", "Paycheck", datetime.date(2026, 4, 30))

    def test_form_is_cleared_after_a_successful_add(self, ui_harness) -> None:
        """A successful add returns every field to its default."""
        at = fill_add_form(ui_harness.open("transactions"), type="income", amount="2500.00", category="salary",
                           description="Paycheck", date=datetime.date(2026, 4, 30))
        assert at.success[0].value == "Added: 2026-04-30 · salary · Paycheck · $2,500.00"
        assert (at.selectbox(key="add_type").value, at.text_input(key="add_amount").value,
                at.selectbox(key="add_category").value, at.text_input(key="add_description").value,
                at.date_input(key="add_date").value) == (
            "expense", "", "salary", "", datetime.date(2026, 5, 15))


class TestDelete:
    def test_delete_requires_confirmation(self, ui_harness) -> None:
        ui_harness.seed(txn("expense", "5.00", "food", "Coffee", "2026-05-01"))
        at = ui_harness.open("transactions")
        at.button(key="delete_button").click().run()
        assert at.warning[0].value == "Tick the confirmation box to delete."
        assert len(ui_harness.stored().list_all()) == 1

    def test_confirmed_delete_removes_from_disk(self, ui_harness) -> None:
        keep, remove = ui_harness.seed(
            txn("expense", "5.00", "food", "Keep", "2026-05-01"),
            txn("expense", "7.00", "food", "Remove", "2026-05-02"),
        )
        at = ui_harness.open("transactions")
        at.selectbox(key="manage_choice").set_value(str(remove.id))
        at.checkbox(key="delete_confirm").check()
        at.button(key="delete_button").click().run()

        assert at.success[0].value == "Deleted: 2026-05-02 · food · Remove · -$7.00"
        assert [t.id for t in ui_harness.stored().list_all()] == [keep.id]

    def test_delete_survives_restart(self, ui_harness) -> None:
        (only,) = ui_harness.seed(txn("expense", "5.00", "food", "Coffee", "2026-05-01"))
        at = ui_harness.open("transactions")
        at.selectbox(key="manage_choice").set_value(str(only.id))
        at.checkbox(key="delete_confirm").check()
        at.button(key="delete_button").click().run()

        reopened = ui_harness.open("transactions")
        assert reopened.info[0].value == "No transactions yet."


class TestPersistenceAndErrors:
    def test_saved_transactions_appear_after_restart(self, ui_harness) -> None:
        fill_add_form(ui_harness.open("transactions"))
        table = ui_harness.open("transactions").dataframe[0].value
        assert list(table["Description"]) == ["Groceries"]

    @pytest.mark.parametrize("page", ["dashboard", "transactions"])
    @pytest.mark.parametrize(
        "content",
        ["{not json", '{"schema_version": 99, "transactions": []}'],
        ids=["malformed", "unknown-schema"],
    )
    def test_unreadable_file_shows_error_and_is_left_unchanged(self, ui_harness, page, content) -> None:
        ui_harness.transactions_file.write_text(content, encoding="utf-8")
        at = ui_harness.open(page)
        assert not at.exception
        assert at.error[0].value.startswith("Your data could not be loaded")
        assert not at.text_input  # the page stopped before showing any form
        assert ui_harness.transactions_file.read_text(encoding="utf-8") == content


class TestV0DataFile:
    """ST-04: a data file written by v0 opens in v1 with nothing lost (F5, R2)."""

    FIXTURE = Path(__file__).parent / "fixtures" / "v0_transactions.json"

    def test_v0_file_opens_and_lists_every_transaction(self, ui_harness) -> None:
        ui_harness.transactions_file.write_bytes(self.FIXTURE.read_bytes())
        at = ui_harness.open("transactions")
        assert not at.exception and not at.error
        table = at.dataframe[0].value
        assert len(table) == 4
        assert "-$999,999,999,999.99" in list(table["Amount"])

    def test_adding_after_opening_v0_file_upgrades_it_and_keeps_old_rows(self, ui_harness) -> None:
        ui_harness.transactions_file.write_bytes(self.FIXTURE.read_bytes())
        fill_add_form(ui_harness.open("transactions"))
        on_disk = json.loads(ui_harness.transactions_file.read_text())
        assert on_disk["schema_version"] == 2
        assert len(on_disk["transactions"]) == 5


def button(at, label: str):
    matches = [b for b in at.button if b.label == label]
    assert matches, f"no button labelled {label!r}"
    return matches[0]


class TestEdit:
    """ST-05: edit a transaction; every view reflects it (F12)."""

    def test_form_is_prefilled_with_the_chosen_transaction(self, ui_harness) -> None:
        (t,) = ui_harness.seed(txn("expense", "12.34", "transportation", "Bus pass", "2026-05-02"))
        at = ui_harness.open("transactions")
        sid = str(t.id)
        assert at.selectbox(key=f"edit_type_{sid}").value == "expense"
        assert at.text_input(key=f"edit_amount_{sid}").value == "12.34"
        assert at.selectbox(key=f"edit_category_{sid}").value == "transportation"
        assert at.text_input(key=f"edit_description_{sid}").value == "Bus pass"
        assert at.date_input(key=f"edit_date_{sid}").value == datetime.date(2026, 5, 2)

    def test_picking_another_transaction_refills_the_form(self, ui_harness) -> None:
        first, second = ui_harness.seed(
            txn("expense", "1.00", "food", "First", "2026-05-01"),
            txn("expense", "2.00", "food", "Second", "2026-05-02"),
        )
        at = ui_harness.open("transactions")
        at.selectbox(key="manage_choice").set_value(str(first.id)).run()
        assert at.text_input(key=f"edit_description_{first.id}").value == "First"

    def test_edit_saves_and_updates_list_and_dashboard(self, ui_harness) -> None:
        ui_harness.seed(txn("income", "1000.00", "salary", "Pay", "2026-05-01"))
        (t,) = ui_harness.seed(txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
        at = ui_harness.open("transactions")
        sid = str(t.id)
        at.selectbox(key="manage_choice").set_value(sid).run()
        at.text_input(key=f"edit_amount_{sid}").input("75.50")
        at.selectbox(key=f"edit_category_{sid}").set_value("entertainment")
        at.text_input(key=f"edit_description_{sid}").input("Concert")
        at.date_input(key=f"edit_date_{sid}").set_value(datetime.date(2026, 4, 20))
        button(at, "Save changes").click().run()

        assert not at.error
        assert at.success[0].value == "Saved: 2026-04-20 · entertainment · Concert · -$75.50"
        stored = ui_harness.stored().get(t.id)
        assert (stored.amount, stored.category, stored.date) == (Decimal("75.50"), "entertainment", datetime.date(2026, 4, 20))
        assert "Concert" in list(at.dataframe[0].value["Description"])

        dash = ui_harness.open()
        assert metric(dash, "Balance (all time)").value == "$924.50"
        assert metric(dash, "Expenses").value == "$0.00"  # moved out of May (today is 2026-05-15)

    @pytest.mark.parametrize(
        "widget, value, expected",
        [
            ("amount", "", "Amount: must not be empty"),
            ("amount", "3.141", "Amount: must have at most 2 decimal places"),
            ("description", " ", "Description: must not be empty"),
        ],
    )
    def test_invalid_edit_shows_error_and_changes_nothing(self, ui_harness, widget, value, expected) -> None:
        (t,) = ui_harness.seed(txn("expense", "50.00", "food", "Dinner", "2026-05-10"))
        before = ui_harness.transactions_file.read_bytes()
        at = ui_harness.open("transactions")
        at.text_input(key=f"edit_{widget}_{t.id}").input(value)
        button(at, "Save changes").click().run()
        assert at.error[0].value == expected
        assert not at.success
        assert ui_harness.transactions_file.read_bytes() == before
