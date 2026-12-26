"""Unit tests for JsonBudgetRepository (F9)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.domain.budget import Budget
from src.domain.exceptions import BudgetNotFound, PersistenceError, UnsupportedSchemaVersion
from src.repository.json_budget_repository import SCHEMA_VERSION, JsonBudgetRepository


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "budgets.json"


@pytest.fixture
def repo(path: Path) -> JsonBudgetRepository:
    r = JsonBudgetRepository(path)
    r.load()
    return r


def test_missing_file_is_empty(repo: JsonBudgetRepository) -> None:
    assert repo.list_all() == []


def test_set_get_and_list_sorted(repo: JsonBudgetRepository) -> None:
    repo.set(Budget("housing", Decimal("1200")))
    repo.set(Budget("food", Decimal("450")))
    assert repo.get("food") == Budget("food", Decimal("450"))
    assert [b.category for b in repo.list_all()] == ["food", "housing"]


def test_set_replaces_existing_category(repo: JsonBudgetRepository) -> None:
    repo.set(Budget("food", Decimal("450")))
    repo.set(Budget("food", Decimal("500")))
    assert repo.list_all() == [Budget("food", Decimal("500"))]


def test_remove(repo: JsonBudgetRepository) -> None:
    repo.set(Budget("food", Decimal("450")))
    repo.remove("food")
    assert repo.list_all() == []


@pytest.mark.parametrize("action", ["get", "remove"])
def test_unknown_category_raises(repo: JsonBudgetRepository, action: str) -> None:
    with pytest.raises(BudgetNotFound) as exc:
        getattr(repo, action)("food")
    assert exc.value.category == "food"


def test_changes_are_not_written_until_save(repo: JsonBudgetRepository, path: Path) -> None:
    repo.set(Budget("food", Decimal("450")))
    assert not path.exists()
    repo.save()
    assert json.loads(path.read_text()) == {
        "schema_version": SCHEMA_VERSION,
        "budgets": [{"category": "food", "monthly_limit": "450"}],
    }


def test_round_trip_keeps_exact_amounts(repo: JsonBudgetRepository, path: Path) -> None:
    repo.set(Budget("food", Decimal("450.10")))
    repo.set(Budget("other", Decimal("999999999999.99")))
    repo.save()
    fresh = JsonBudgetRepository(path)
    fresh.load()
    assert fresh.list_all() == repo.list_all()


@pytest.mark.parametrize(
    "entries",
    [
        [{"category": "food"}],
        [{"category": "food", "monthly_limit": "abc"}],
        [{"category": "food", "monthly_limit": "0"}],
        [{"category": "food", "monthly_limit": "-5"}],
        [{"category": "food", "monthly_limit": "NaN"}],
        [{"category": "food", "monthly_limit": 450}],
        [{"category": 7, "monthly_limit": "450"}],
        ["food"],
        [{"category": "food", "monthly_limit": "1"}, {"category": "food", "monthly_limit": "2"}],
    ],
    ids=["missing-limit", "non-numeric", "zero", "negative", "nan", "number-not-string",
         "category-not-string", "not-object", "duplicate"],
)
def test_invalid_entries_raise_persistence_error(path: Path, entries) -> None:
    path.write_text(json.dumps({"schema_version": 1, "budgets": entries}))
    with pytest.raises(PersistenceError):
        JsonBudgetRepository(path).load()


def test_unknown_version_raises(path: Path) -> None:
    path.write_text(json.dumps({"schema_version": 2, "budgets": []}))
    with pytest.raises(UnsupportedSchemaVersion):
        JsonBudgetRepository(path).load()
