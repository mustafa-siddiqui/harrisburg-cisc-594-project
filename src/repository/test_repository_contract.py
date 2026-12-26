"""Contract tests: every Repository implementation must pass these.

The same tests run against all three JSON repositories, so the shared
promises in src/repository/repository_interface.py are checked once for
each of them rather than written (unevenly) three times.
"""

from __future__ import annotations

import datetime
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, List
from uuid import uuid4

import pytest

from src.domain.budget import Budget
from src.domain.exceptions import NotFoundError, PersistenceError, UnsupportedSchemaVersion
from src.domain.recurring_rule import Frequency, RecurringRule
from src.domain.transaction import Transaction, TransactionType
from src.repository.json_budget_repository import JsonBudgetRepository
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from src.repository.json_transaction_repository import JsonTransactionRepository
from src.repository.repository_interface import Repository

D = datetime.date


@dataclass
class Subject:
    """How to build, fill and identify items for one repository."""

    name: str
    make_repo: Callable[[Path], Repository]
    file_name: str
    items_key: str
    make_items: Callable[[], List[Any]]  # three items, deliberately not in list order
    store: Callable[[Repository, Any], None]  # the repository's own way to add an item
    key_of: Callable[[Any], Any]
    missing_key: Callable[[], Any]
    sort_key: Callable[[Any], Any]


def _txn(day: int, amount: str = "10.00") -> Transaction:
    return Transaction(id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal(amount),
                       category="food", description=f"Day {day}", date=D(2026, 5, day))


def _rule(day: int) -> RecurringRule:
    return RecurringRule(id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal("5.00"), category="food",
                         description=f"Rule {day}", frequency=Frequency.WEEKLY, start_date=D(2026, 5, day))


SUBJECTS = [
    Subject(
        name="transactions",
        make_repo=JsonTransactionRepository,
        file_name="transactions.json",
        items_key="transactions",
        make_items=lambda: [_txn(20), _txn(3), _txn(11)],
        store=lambda repo, item: repo.add(item),
        key_of=lambda t: t.id,
        missing_key=uuid4,
        sort_key=lambda t: (t.date, str(t.id)),
    ),
    Subject(
        name="budgets",
        make_repo=JsonBudgetRepository,
        file_name="budgets.json",
        items_key="budgets",
        make_items=lambda: [Budget("housing", Decimal("1200")), Budget("entertainment", Decimal("50")),
                            Budget("food", Decimal("450.10"))],
        store=lambda repo, item: repo.set(item),
        key_of=lambda b: b.category,
        missing_key=lambda: "utilities",
        sort_key=lambda b: b.category,
    ),
    Subject(
        name="recurring_rules",
        make_repo=JsonRecurringRuleRepository,
        file_name="recurring_rules.json",
        items_key="recurring_rules",
        make_items=lambda: [_rule(20), _rule(3), _rule(11)],
        store=lambda repo, item: repo.add(item),
        key_of=lambda r: r.id,
        missing_key=uuid4,
        sort_key=lambda r: (r.start_date, str(r.id)),
    ),
]


@pytest.fixture(params=SUBJECTS, ids=lambda s: s.name)
def subject(request) -> Subject:
    return request.param


@pytest.fixture
def path(subject: Subject, tmp_path: Path) -> Path:
    return tmp_path / subject.file_name


def filled(subject: Subject, path: Path):
    repo = subject.make_repo(path)
    repo.load()
    items = subject.make_items()
    for item in items:
        subject.store(repo, item)
    return repo, items


def same(a: List[Any], b: List[Any]) -> bool:
    """Compare every field. (Transaction equality looks at the id only.)"""
    return [vars(x) for x in a] == [vars(y) for y in b]


# --- Reading ------------------------------------------------------------------

def test_missing_file_loads_as_empty_and_is_not_created(subject, path) -> None:
    repo = subject.make_repo(path)
    repo.load()
    assert repo.list_all() == []
    assert not path.exists()


def test_get_returns_the_stored_item(subject, path) -> None:
    repo, items = filled(subject, path)
    for item in items:
        assert repo.get(subject.key_of(item)) is item


def test_get_missing_key_raises_not_found(subject, path) -> None:
    repo, _ = filled(subject, path)
    key = subject.missing_key()
    with pytest.raises(NotFoundError) as exc:
        repo.get(key)
    assert exc.value.key == key


def test_list_all_uses_the_documented_order(subject, path) -> None:
    repo, items = filled(subject, path)
    assert repo.list_all() == sorted(items, key=subject.sort_key)


# --- Persisting ---------------------------------------------------------------

def test_nothing_is_written_until_save(subject, path) -> None:
    filled(subject, path)
    assert not path.exists()


def test_save_then_load_round_trips_every_field(subject, path) -> None:
    repo, _ = filled(subject, path)
    repo.save()
    fresh = subject.make_repo(path)
    fresh.load()
    assert same(fresh.list_all(), repo.list_all())


def test_save_leaves_no_temporary_file(subject, path) -> None:
    repo, _ = filled(subject, path)
    repo.save()
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_load_replaces_unsaved_changes(subject, path) -> None:
    repo, _ = filled(subject, path)
    repo.save()
    extra = subject.make_items()[0]
    if subject.name == "budgets":
        extra = Budget("utilities", Decimal("99"))
    subject.store(repo, extra)
    repo.load()
    assert len(repo.list_all()) == 3


def test_failed_save_keeps_the_previous_file(subject, path, monkeypatch) -> None:
    repo, _ = filled(subject, path)
    repo.save()
    before = path.read_bytes()
    repo2, _ = filled(subject, path)  # different items

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("src.repository.json_file.os.replace", fail)
    with pytest.raises(PersistenceError):
        repo2.save()
    assert path.read_bytes() == before


# --- Bad stored data ------------------------------------------------------------

@pytest.mark.parametrize(
    "content",
    ["{not json", "[]", '{"schema_version": 1}', '{"schema_version": 1, "%s": {}}', '{"schema_version": 1, "%s": ["x"]}'],
    ids=["malformed", "not-an-object", "items-missing", "items-not-a-list", "entry-not-an-object"],
)
def test_unreadable_file_raises_and_is_left_unchanged(subject, path, content) -> None:
    text = content.replace("%s", subject.items_key)
    path.write_text(text)
    repo = subject.make_repo(path)
    with pytest.raises(PersistenceError):
        repo.load()
    assert path.read_text() == text


@pytest.mark.parametrize("version", [None, 0, 99, "1", True])
def test_unknown_schema_version_raises(subject, path, version) -> None:
    text = json.dumps({"schema_version": version, subject.items_key: []})
    path.write_text(text)
    with pytest.raises(UnsupportedSchemaVersion):
        subject.make_repo(path).load()
    assert path.read_text() == text


def test_failed_load_keeps_nothing_from_the_bad_file(subject, path) -> None:
    repo, items = filled(subject, path)
    repo.save()
    good = json.loads(path.read_text())
    path.write_text(json.dumps({**good, subject.items_key: good[subject.items_key] + ["broken"]}))
    with pytest.raises(PersistenceError):
        repo.load()
    assert same(repo.list_all(), sorted(items, key=subject.sort_key))  # the previous state stays


def test_duplicate_keys_in_the_file_are_rejected(subject, path) -> None:
    repo, _ = filled(subject, path)
    repo.save()
    data = json.loads(path.read_text())
    data[subject.items_key].append(data[subject.items_key][0])
    path.write_text(json.dumps(data))
    with pytest.raises(PersistenceError):
        subject.make_repo(path).load()


def test_all_repositories_are_repositories(subject, path) -> None:
    assert isinstance(subject.make_repo(path), Repository)
