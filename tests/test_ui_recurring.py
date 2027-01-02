"""UI tests for recurring transactions (F11)."""

from __future__ import annotations

import datetime
from decimal import Decimal

from src.domain.budget import Budget
from src.domain.exceptions import PersistenceError
from src.repository.json_budget_repository import JsonBudgetRepository
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from src.repository.json_transaction_repository import JsonTransactionRepository
from tests.ui_harness import BUDGET_COLUMNS, table

D = datetime.date
RULE_COLUMNS = ("Description", "Amount", "Category", "Schedule", "Starts", "Ends", "Next", "Status")


def fill(at, *, amount="1200.00", category="housing", description="Rent", frequency="monthly",
         start=None, end=None, type="expense"):
    at.selectbox(key="rule_type").set_value(type)
    at.text_input(key="rule_amount").input(amount)
    at.selectbox(key="rule_category").set_value(category)
    at.text_input(key="rule_description").input(description)
    at.selectbox(key="rule_frequency").set_value(frequency)
    if start is not None:
        at.date_input(key="rule_start").set_value(start)
    if end is not None:
        at.date_input(key="rule_end").set_value(end)
    next(b for b in at.button if b.label == "Create").click()
    return at.run()


def rules(ui_harness):
    repo = JsonRecurringRuleRepository(ui_harness.rules_file)
    repo.load()
    return repo.list_all()


def dates(ui_harness):
    return [t.date for t in ui_harness.stored().list_all()]


def test_empty_state(ui_harness) -> None:
    at = ui_harness.open("recurring")
    assert not at.exception
    assert at.info[0].value == "No recurring transactions yet."


def test_start_today_creates_rule_and_first_transaction_without_asking(ui_harness) -> None:
    at = fill(ui_harness.open("recurring"))  # today is 2026-05-15
    assert not at.warning
    assert at.success[0].value == "Created: Rent, monthly on day 15. Added 1 transaction."
    assert dates(ui_harness) == [D(2026, 5, 15)]
    row = table(at, *RULE_COLUMNS).to_dict("records")[0]
    assert row == {"Description": "Rent", "Amount": "-$1,200.00", "Category": "housing",
                   "Schedule": "Monthly on day 15", "Starts": "2026-05-15", "Ends": "—",
                   "Next": "2026-06-15", "Status": "Active"}


def rule_form(at) -> tuple:
    """Every field of the New recurring transaction form."""
    return (at.selectbox(key="rule_type").value, at.text_input(key="rule_amount").value,
            at.selectbox(key="rule_category").value, at.text_input(key="rule_description").value,
            at.selectbox(key="rule_frequency").value, at.date_input(key="rule_start").value,
            at.date_input(key="rule_end").value)


def test_form_is_cleared_after_a_rule_is_created(ui_harness) -> None:
    """Like the other forms, the form is empty again after a successful create."""
    at = fill(ui_harness.open("recurring"), frequency="weekly", type="income", category="salary")
    assert len(at.success) == 1 and len(rules(ui_harness)) == 1
    assert rule_form(at) == ("expense", "", "salary", "", "monthly", D(2026, 5, 15), None)


def test_form_is_cleared_after_a_confirmed_past_start(ui_harness) -> None:
    """Confirming a past start date also clears the form."""
    at = fill(ui_harness.open("recurring"), start=D(2026, 3, 1))
    next(b for b in at.button if b.key == "confirm_rule").click()
    at.run()
    assert at.success[0].value == "Created: Rent, monthly on day 1. Added 3 transactions."
    assert rule_form(at) == ("expense", "", "salary", "", "monthly", D(2026, 5, 15), None)


def test_form_keeps_values_after_an_error(ui_harness) -> None:
    """A failed create leaves everything the user entered."""
    at = fill(ui_harness.open("recurring"), amount="abc", start=D(2026, 6, 1), end=D(2026, 12, 31))
    assert at.error[0].value == "Amount: not a valid decimal"
    assert rule_form(at) == ("expense", "abc", "housing", "Rent", "monthly", D(2026, 6, 1), D(2026, 12, 31))


def test_future_start_adds_nothing_yet(ui_harness) -> None:
    at = fill(ui_harness.open("recurring"), start=D(2026, 6, 1), frequency="weekly")
    assert at.success[0].value == "Created: Rent, weekly on Monday. Added 0 transactions."
    assert dates(ui_harness) == []
    assert table(at, *RULE_COLUMNS)["Next"][0] == "2026-06-01"


def test_past_start_asks_first_then_creates_the_shown_count(ui_harness) -> None:
    """The user sees how many past transactions will be added and confirms."""
    at = fill(ui_harness.open("recurring"), start=D(2026, 1, 31))
    assert at.warning[0].value == (
        "The start date is in the past. Creating this will add 4 transactions now, "
        "dated 2026-01-31 to 2026-04-30."
    )
    assert rules(ui_harness) == [] and not ui_harness.transactions_file.exists()
    at.button(key="confirm_rule").click().run()
    assert at.success[0].value == "Created: Rent, monthly on day 31. Added 4 transactions."
    assert dates(ui_harness) == [D(2026, 1, 31), D(2026, 2, 28), D(2026, 3, 31), D(2026, 4, 30)]


def test_past_start_can_be_discarded(ui_harness) -> None:
    at = fill(ui_harness.open("recurring"), start=D(2026, 1, 1))
    at.button(key="discard_rule").click().run()
    assert not at.warning
    assert rules(ui_harness) == [] and dates(ui_harness) == []


def test_invalid_input_shows_error_and_saves_nothing(ui_harness) -> None:
    at = fill(ui_harness.open("recurring"), amount="0")
    assert at.error[0].value.startswith("Amount: must be greater than zero")
    at = fill(ui_harness.open("recurring"), start=D(2026, 6, 1), end=D(2026, 5, 31))
    assert at.error[0].value == "End date: must not be before the start date"
    assert rules(ui_harness) == [] and not ui_harness.transactions_file.exists()


def test_leap_february_from_jan_31(ui_harness) -> None:
    """A monthly rule from Jan 31, 2028 gives Feb 29, then Mar 31, then Apr 30."""
    ui_harness.clock.set_today(D(2028, 1, 31))
    fill(ui_harness.open("recurring"))
    for day in (D(2028, 2, 29), D(2028, 3, 31), D(2028, 4, 30)):
        ui_harness.clock.set_today(day)
        ui_harness.open()
    assert dates(ui_harness) == [D(2028, 1, 31), D(2028, 2, 29), D(2028, 3, 31), D(2028, 4, 30)]


def test_weekly_catches_up_after_a_long_gap(ui_harness) -> None:
    """A weekly rule adds every missed week when the app is not opened for 10 weeks."""
    fill(ui_harness.open("recurring"), frequency="weekly", amount="15.00", category="food", description="Lunch")
    ui_harness.clock.set_today(D(2026, 7, 24))
    at = ui_harness.open()
    assert at.toast[0].value == "Added 10 recurring transactions due by today."
    assert len(dates(ui_harness)) == 11 and len(set(dates(ui_harness))) == 11


def test_restarting_repeatedly_creates_no_duplicates(ui_harness) -> None:
    """Opening the app again and again never adds a transaction twice."""
    fill(ui_harness.open("recurring"), start=D(2026, 3, 1))
    fresh = ui_harness.open("recurring")  # an unconfirmed rule is not saved and not pending in a new session
    assert rules(ui_harness) == [] and not [b for b in fresh.button if b.key == "confirm_rule"]
    at = fill(ui_harness.open("recurring"), start=D(2026, 3, 1))
    at.button(key="confirm_rule").click().run()
    for page in ("dashboard", "transactions", "budgets", "recurring", "dashboard"):
        at = ui_harness.open(page)
        assert not at.toast
    assert dates(ui_harness) == [D(2026, 3, 1), D(2026, 4, 1), D(2026, 5, 1)]


def test_deleted_generated_transaction_does_not_return(ui_harness) -> None:
    """A deleted recurring transaction is not created again."""
    at = fill(ui_harness.open("recurring"), start=D(2026, 3, 1))
    at.button(key="confirm_rule").click().run()
    april = next(t for t in ui_harness.stored().list_all() if t.date == D(2026, 4, 1))
    at = ui_harness.open("transactions")
    at.selectbox(key="manage_choice").set_value(str(april.id)).run()
    at.checkbox(key="delete_confirm").check()
    at.button(key="delete_button").click().run()
    for _ in range(3):
        ui_harness.open()
    assert dates(ui_harness) == [D(2026, 3, 1), D(2026, 5, 1)]
    ui_harness.clock.set_today(D(2026, 6, 1))
    ui_harness.open()
    assert dates(ui_harness) == [D(2026, 3, 1), D(2026, 5, 1), D(2026, 6, 1)]


def test_cancel_keeps_history_and_stops_new_transactions(ui_harness) -> None:
    """Cancelling keeps the transactions already added and adds no more."""
    at = fill(ui_harness.open("recurring"), start=D(2026, 4, 1))
    at.button(key="confirm_rule").click().run()
    at.button(key="cancel_button").click().run()
    assert at.warning[0].value == "Tick the confirmation box to cancel."
    at.checkbox(key="cancel_confirm").check()
    at.button(key="cancel_button").click().run()
    assert at.success[0].value == "Cancelled: Rent. Existing transactions were kept."
    row = table(at, *RULE_COLUMNS).to_dict("records")[0]
    assert (row["Status"], row["Next"]) == ("Cancelled 2026-05-15", "—")
    assert not [s for s in at.subheader if s.value == "Cancel a recurring transaction"]
    ui_harness.clock.set_today(D(2026, 9, 1))
    ui_harness.open()
    assert dates(ui_harness) == [D(2026, 4, 1), D(2026, 5, 1)]


def test_ended_rule_is_shown_as_ended(ui_harness) -> None:
    at = fill(ui_harness.open("recurring"), start=D(2026, 3, 10), end=D(2026, 4, 10))
    at.button(key="confirm_rule").click().run()
    row = table(at, *RULE_COLUMNS).to_dict("records")[0]
    assert (row["Ends"], row["Next"], row["Status"]) == ("2026-04-10", "—", "Ended")


def test_recurring_expense_pushes_budget_to_over(ui_harness) -> None:
    """A weekly $30 expense takes a $100 food budget past 80% and then 100%."""
    repo = JsonBudgetRepository(ui_harness.budgets_file)
    repo.set(Budget("food", Decimal("100")))
    repo.save()
    ui_harness.clock.set_today(D(2026, 5, 1))
    fill(ui_harness.open("recurring"), frequency="weekly", amount="30.00", category="food", description="Meal kit")
    expected = {D(2026, 5, 8): "On Track", D(2026, 5, 15): "Warning", D(2026, 5, 22): "Over"}
    for day, status in expected.items():
        ui_harness.clock.set_today(day)
        (row,) = table(ui_harness.open(), *BUDGET_COLUMNS).to_dict("records")
        assert row["Status"] == status, day


def test_unreadable_rules_file_stops_the_app_and_is_left_unchanged(ui_harness) -> None:
    """An unreadable rules file stops the app and is left unchanged."""
    ui_harness.rules_file.write_text('{"schema_version": 1, "recurring_rules": [{"id": "broken"}]}')
    at = ui_harness.open("recurring")
    assert at.error[0].value.startswith("Your data could not be loaded")
    assert ui_harness.rules_file.read_text() == '{"schema_version": 1, "recurring_rules": [{"id": "broken"}]}'


def test_failed_generation_shows_error_without_losing_data(ui_harness, monkeypatch) -> None:
    fill(ui_harness.open("recurring"))
    before = ui_harness.transactions_file.read_bytes()
    ui_harness.clock.set_today(D(2026, 6, 15))

    def fail(self):
        raise PersistenceError("disk full")

    # A nested context, so leaving it does not undo the ui_harness fixture's patches.
    with monkeypatch.context() as patch:
        patch.setattr(JsonTransactionRepository, "save", fail)
        at = ui_harness.open()
        assert at.error[0].value.startswith("Recurring transactions could not be saved. Nothing was lost")
        assert ui_harness.transactions_file.read_bytes() == before
    ui_harness.open()
    assert dates(ui_harness) == [D(2026, 5, 15), D(2026, 6, 15)]
