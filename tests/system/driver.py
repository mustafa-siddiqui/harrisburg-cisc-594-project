"""Drives the app's pages the way a user would, for the v1 system tests.

Every action goes through the real widgets (forms, pickers, checkboxes,
buttons), and every reading comes from what the page shows: messages,
headings, metrics and tables.
"""

from __future__ import annotations

import datetime
from typing import Callable, Dict, List, Optional, Tuple
from uuid import UUID

from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button

from tests.ui_harness import PAGES, UiHarness, metric, table

TRANSACTION_COLUMNS: Tuple[str, ...] = ("Date", "Type", "Category", "Description", "Amount")
RULE_COLUMNS: Tuple[str, ...] = ("Description", "Amount", "Category", "Schedule", "Starts", "Ends", "Next", "Status")
BUDGET_LIST_COLUMNS: Tuple[str, ...] = ("Category", "Monthly limit")


class App:
    """One user's session with the app. Call ``open()`` before anything else."""

    at: AppTest

    def __init__(self, ui_harness: UiHarness) -> None:
        self.ui: UiHarness = ui_harness

    # --- Sessions and pages ---------------------------------------------------

    def open(self, page: str = "dashboard") -> "App":
        """Start a new session (a restart: nothing is kept in memory)."""
        self.at = self.ui.open(page)
        return self

    def go(self, page: str) -> "App":
        """Switch page within the current session."""
        self.at.switch_page(PAGES[page]).run()
        return self

    # --- Reading the page -------------------------------------------------------

    def success(self) -> Optional[str]:
        return self.at.success[0].value if self.at.success else None

    def warning(self) -> Optional[str]:
        return self.at.warning[0].value if self.at.warning else None

    def error(self) -> Optional[str]:
        return self.at.error[0].value if self.at.error else None

    def info(self) -> Optional[str]:
        return self.at.info[0].value if self.at.info else None

    def toasts(self) -> List[str]:
        return [t.value for t in self.at.toast]

    def subheader(self, starts_with: str) -> Optional[str]:
        return next((s.value for s in self.at.subheader if s.value.startswith(starts_with)), None)

    def captions(self) -> List[str]:
        return [c.value for c in self.at.caption]

    def metric(self, label: str) -> str:
        return metric(self.at, label).value

    def rows(self, *columns: str) -> List[Dict[str, str]]:
        return [{str(k): str(v) for k, v in row.items()} for row in table(self.at, *columns).to_dict("records")]

    def column(self, name: str, *columns: str) -> List[str]:
        return [row[name] for row in self.rows(*columns)]

    def budget_row(self, category: str, *columns: str) -> Dict[str, str]:
        return next(r for r in self.rows(*columns) if r["Category"] == category)

    # --- Transactions page ------------------------------------------------------

    def add(self, type: str, amount: str, category: str, description: str, date: datetime.date) -> "App":
        self.at.selectbox(key="add_type").set_value(type)
        self.at.text_input(key="add_amount").input(amount)
        self.at.selectbox(key="add_category").set_value(category)
        self.at.text_input(key="add_description").input(description)
        self.at.date_input(key="add_date").set_value(date)
        return self.click("Add transaction")

    def choose(self, txn_id: UUID) -> "App":
        self.at.selectbox(key="manage_choice").set_value(str(txn_id)).run()
        return self

    def edit_form(self, txn_id: UUID) -> Dict[str, object]:
        k: str = str(txn_id)
        return {
            "type": self.at.selectbox(key=f"edit_type_{k}").value,
            "amount": self.at.text_input(key=f"edit_amount_{k}").value,
            "category": self.at.selectbox(key=f"edit_category_{k}").value,
            "description": self.at.text_input(key=f"edit_description_{k}").value,
            "date": self.at.date_input(key=f"edit_date_{k}").value,
        }

    def edit(self, txn_id: UUID, **changes: object) -> "App":
        k: str = str(txn_id)
        widgets: Dict[str, Callable[..., object]] = {
            "type": self.at.selectbox(key=f"edit_type_{k}").set_value,
            "amount": self.at.text_input(key=f"edit_amount_{k}").input,
            "category": self.at.selectbox(key=f"edit_category_{k}").set_value,
            "description": self.at.text_input(key=f"edit_description_{k}").input,
            "date": self.at.date_input(key=f"edit_date_{k}").set_value,
        }
        for field, value in changes.items():
            widgets[field](value)
        return self.click("Save changes")

    def delete(self, confirm: bool) -> "App":
        if confirm:
            self.at.checkbox(key="delete_confirm").check()
        self.at.button(key="delete_button").click().run()
        return self

    # --- Date filter (sidebar) --------------------------------------------------

    def filter_on(self) -> "App":
        self.at.checkbox(key="filter_on").check().run()
        return self

    def filter_off(self) -> "App":
        self.at.checkbox(key="filter_on").uncheck().run()
        return self

    def filter_dates(self) -> Tuple[datetime.date, datetime.date]:
        start: object = self.at.date_input(key="filter_start").value
        end: object = self.at.date_input(key="filter_end").value
        assert isinstance(start, datetime.date) and isinstance(end, datetime.date), (start, end)
        return start, end

    def set_range(self, start: datetime.date, end: datetime.date) -> "App":
        self.at.date_input(key="filter_start").set_value(start)
        self.at.date_input(key="filter_end").set_value(end)
        self.at.run()
        return self

    # --- Budgets page -----------------------------------------------------------

    def set_budget(self, category: str, limit: str) -> "App":
        self.at.selectbox(key="budget_category").set_value(category)
        self.at.text_input(key="budget_limit").input(limit)
        return self.click("Save budget")

    def budget_options(self) -> List[str]:
        return list(self.at.selectbox(key="budget_category").options)

    def remove_budget(self, category: str) -> "App":
        self.at.selectbox(key="remove_choice").set_value(category)
        self.at.button(key="remove_button").click().run()
        return self

    # --- Recurring page ---------------------------------------------------------

    def create_rule(self, type: str, amount: str, category: str, description: str, frequency: str,
                    start: datetime.date, end: Optional[datetime.date] = None) -> "App":
        self.at.selectbox(key="rule_type").set_value(type)
        self.at.text_input(key="rule_amount").input(amount)
        self.at.selectbox(key="rule_category").set_value(category)
        self.at.text_input(key="rule_description").input(description)
        self.at.selectbox(key="rule_frequency").set_value(frequency)
        self.at.date_input(key="rule_start").set_value(start)
        if end is not None:
            self.at.date_input(key="rule_end").set_value(end)
        return self.click("Create")

    def has_button(self, key: str) -> bool:
        return any(b.key == key for b in self.at.button)

    def button_label(self, key: str) -> str:
        return self.at.button(key=key).label

    def confirm_rule(self) -> "App":
        self.at.button(key="confirm_rule").click().run()
        return self

    def cancel_rule(self, confirm: bool) -> "App":
        if confirm:
            self.at.checkbox(key="cancel_confirm").check()
        self.at.button(key="cancel_button").click().run()
        return self

    # --- Shared -------------------------------------------------------------------

    def click(self, label: str) -> "App":
        button: Button = next(b for b in self.at.button if b.label == label)
        button.click().run()
        return self
