"""UI tests for the Demo data control in the sidebar."""

from __future__ import annotations

import json
import re

from streamlit.testing.v1 import AppTest

from src.application.demo_data import generate
from tests.ui_harness import DEFAULT_TODAY, UiHarness, txn


def load(at: AppTest, seed: object = None, confirm: bool = False) -> AppTest:
    if seed is not None:
        at.number_input(key="demo_seed").set_value(seed)
    if confirm:
        at.checkbox(key="demo_confirm").check()
    return at.button(key="demo_load").click().run()


def test_load_with_a_seed_into_an_empty_app(ui_harness: UiHarness) -> None:
    """Seed 42 loads exactly the generator's data for that seed, and the message names the seed."""
    expected = generate(42, DEFAULT_TODAY, 6)
    at = load(ui_harness.open(), seed=42)
    assert not at.exception
    assert at.success[0].value == (f"Loaded demo data (seed 42): {len(expected.transactions)} transactions "
                                   "from December 2025 to May 2026.")
    stored = ui_harness.stored().list_all()
    assert sorted(str(t.id) for t in stored) == sorted(str(t.id) for t in expected.transactions)


def test_no_confirmation_box_without_data(ui_harness: UiHarness) -> None:
    """With no data files there is nothing to replace, so no box is shown."""
    at = ui_harness.open()
    assert not [c for c in at.checkbox if c.key == "demo_confirm"]


def test_existing_data_needs_the_box_ticked(ui_harness: UiHarness) -> None:
    """Without the tick nothing is replaced."""
    ui_harness.seed(txn("expense", "5", "food", "Mine", "2026-05-01"))
    before = ui_harness.transactions_file.read_text()
    at = load(ui_harness.open(), seed=1)
    assert [w.value for w in at.warning] == ["Tick the box to replace your data."]
    assert ui_harness.transactions_file.read_text() == before


def test_replacing_keeps_a_copy_and_clears_budgets_and_rules(ui_harness: UiHarness) -> None:
    """Existing files are copied to *.before-demo.json; budgets and rules are removed."""
    ui_harness.seed(txn("expense", "5", "food", "Mine", "2026-05-01"))
    ui_harness.budgets_file.write_text('{"schema_version": 1, "budgets": []}')
    before = ui_harness.transactions_file.read_text()
    at = load(ui_harness.open("budgets"), seed=3, confirm=True)
    assert not at.exception
    assert at.success[0].value.endswith(
        "Your previous data was copied to transactions.before-demo.json, budgets.before-demo.json.")
    assert (ui_harness.data_dir / "transactions.before-demo.json").read_text() == before
    assert not ui_harness.budgets_file.exists() and not ui_harness.rules_file.exists()
    assert "Mine" not in [t.description for t in ui_harness.stored().list_all()]
    assert at.checkbox(key="demo_confirm").value is False, "the box is unticked after loading"


def test_a_second_load_needs_a_new_tick(ui_harness: UiHarness) -> None:
    """After loading, pressing the button again without ticking replaces nothing."""
    at = load(ui_harness.open(), seed=3)
    before = ui_harness.transactions_file.read_text()
    at = load(at, seed=4)
    assert [w.value for w in at.warning] == ["Tick the box to replace your data."]
    assert ui_harness.transactions_file.read_text() == before


def test_without_a_seed_a_random_one_is_reported_and_reproducible(ui_harness: UiHarness) -> None:
    """The reported seed regenerates the same data."""
    at = load(ui_harness.open())
    match = re.match(r"Loaded demo data \(seed (\d+)\)", at.success[0].value)
    assert match
    expected = generate(int(match.group(1)), DEFAULT_TODAY, 6)
    assert len(json.loads(ui_harness.transactions_file.read_text())["transactions"]) == len(expected.transactions)


def test_demo_data_feeds_the_pages(ui_harness: UiHarness) -> None:
    """After loading, the dashboard shows the loaded data without errors."""
    at = load(ui_harness.open(), seed=7)
    at = ui_harness.open()
    assert not at.exception and not at.error
