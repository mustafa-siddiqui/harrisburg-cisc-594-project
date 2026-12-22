"""Unit tests for JsonRecurringRuleRepository (F11)."""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from src.domain.exceptions import PersistenceError, RuleNotFound, UnsupportedSchemaVersion
from src.domain.recurring_rule import Frequency, RecurringRule
from src.domain.transaction import TransactionType
from src.repository.json_recurring_rule_repository import SCHEMA_VERSION, JsonRecurringRuleRepository

D = datetime.date


def make_rule(**overrides) -> RecurringRule:
    fields = dict(
        id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal("1200.00"), category="housing",
        description="Rent", frequency=Frequency.MONTHLY, start_date=D(2026, 1, 31),
    )
    fields.update(overrides)
    return RecurringRule(**fields)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "recurring_rules.json"


@pytest.fixture
def repo(path: Path) -> JsonRecurringRuleRepository:
    r = JsonRecurringRuleRepository(path)
    r.load()
    return r


def test_missing_file_is_empty(repo) -> None:
    assert repo.list_all() == []


def test_add_get_and_list_order(repo) -> None:
    later = make_rule(start_date=D(2026, 6, 1))
    earlier = make_rule(start_date=D(2026, 1, 1))
    repo.add(later)
    repo.add(earlier)
    assert repo.get(later.id) == later
    assert repo.list_all() == [earlier, later]


def test_add_existing_id_is_rejected(repo) -> None:
    r = make_rule()
    repo.add(r)
    with pytest.raises(ValueError):
        repo.add(r)


def test_update(repo) -> None:
    r = make_rule()
    repo.add(r)
    repo.update(r.with_last_generated(D(2026, 3, 31)))
    assert repo.get(r.id).last_generated_date == D(2026, 3, 31)


@pytest.mark.parametrize("action", ["get", "update"])
def test_unknown_rule_raises(repo, action) -> None:
    r = make_rule()
    with pytest.raises(RuleNotFound) as exc:
        repo.get(r.id) if action == "get" else repo.update(r)
    assert exc.value.rule_id == r.id


def test_serialized_format(repo, path) -> None:
    r = make_rule(id=UUID("12345678-1234-5678-1234-567812345678"), end_date=D(2026, 12, 31))
    repo.add(r)
    assert not path.exists()
    repo.save()
    assert json.loads(path.read_text()) == {
        "schema_version": SCHEMA_VERSION,
        "recurring_rules": [{
            "id": "12345678-1234-5678-1234-567812345678", "type": "expense", "amount": "1200.00",
            "category": "housing", "description": "Rent", "frequency": "monthly",
            "start_date": "2026-01-31", "end_date": "2026-12-31", "cancelled_on": None,
            "last_generated_date": None,
        }],
    }


def test_round_trip_every_field(repo, path) -> None:
    rules = [
        make_rule(),
        make_rule(type=TransactionType.INCOME, amount=Decimal("0.01"), category="salary", description="Pay",
                  frequency=Frequency.WEEKLY, start_date=D(2025, 12, 5), end_date=D(2027, 1, 1),
                  cancelled_on=D(2026, 5, 1), last_generated_date=D(2026, 4, 24)),
    ]
    for r in rules:
        repo.add(r)
    repo.save()
    fresh = JsonRecurringRuleRepository(path)
    fresh.load()
    assert sorted(fresh.list_all(), key=lambda r: str(r.id)) == sorted(rules, key=lambda r: str(r.id))


GOOD = {
    "id": "12345678-1234-5678-1234-567812345678", "type": "expense", "amount": "10.00",
    "category": "food", "description": "x", "frequency": "weekly", "start_date": "2026-01-01",
    "end_date": None, "cancelled_on": None, "last_generated_date": None,
}


@pytest.mark.parametrize(
    "change",
    [
        {"frequency": "daily"}, {"type": "transfer"}, {"amount": "0"}, {"amount": "-1"}, {"amount": 10},
        {"amount": "Infinity"}, {"start_date": "2026-02-30"}, {"start_date": None}, {"id": "nope"},
        {"end_date": "2025-12-31"}, {"cancelled_on": 20260101}, {"category": None},
    ],
    ids=lambda c: next(iter(c)) + "=" + repr(next(iter(c.values()))),
)
def test_invalid_entries_raise_persistence_error(path, change) -> None:
    path.write_text(json.dumps({"schema_version": 1, "recurring_rules": [{**GOOD, **change}]}))
    with pytest.raises(PersistenceError):
        JsonRecurringRuleRepository(path).load()


def test_missing_field_and_non_object_entries(path) -> None:
    for entries in ([{k: v for k, v in GOOD.items() if k != "frequency"}], ["rule"], [GOOD, GOOD]):
        path.write_text(json.dumps({"schema_version": 1, "recurring_rules": entries}))
        with pytest.raises(PersistenceError):
            JsonRecurringRuleRepository(path).load()


def test_optional_dates_may_be_absent(path) -> None:
    minimal = {k: v for k, v in GOOD.items() if k not in ("end_date", "cancelled_on", "last_generated_date")}
    path.write_text(json.dumps({"schema_version": 1, "recurring_rules": [minimal]}))
    repo = JsonRecurringRuleRepository(path)
    repo.load()
    assert repo.list_all()[0].end_date is None


def test_unknown_version(path) -> None:
    path.write_text(json.dumps({"schema_version": 2, "recurring_rules": []}))
    with pytest.raises(UnsupportedSchemaVersion):
        JsonRecurringRuleRepository(path).load()


def test_rule_helpers() -> None:
    r = make_rule()
    assert not r.is_cancelled
    assert r.cancelled(D(2026, 2, 1)).is_cancelled
    assert r.cancelled(D(2026, 2, 1)).id == r.id
