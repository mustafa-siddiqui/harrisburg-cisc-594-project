"""JsonRecurringRuleRepository — recurring rules stored in data/recurring_rules.json."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.domain.exceptions import PersistenceError, RuleNotFound
from src.domain.recurring_rule import Frequency, RecurringRule
from src.domain.transaction import TransactionType
from src.repository.json_file import read_items, write_items
from src.repository.recurring_rule_repository_interface import RecurringRuleRepositoryInterface

SCHEMA_VERSION = 1
ITEMS_KEY = "recurring_rules"


class JsonRecurringRuleRepository(RecurringRuleRepositoryInterface):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._rules: Dict[UUID, RecurringRule] = {}

    def list_all(self) -> List[RecurringRule]:
        return sorted(self._rules.values(), key=lambda r: (r.start_date, str(r.id)))

    def get(self, rule_id: UUID) -> RecurringRule:
        if rule_id not in self._rules:
            raise RuleNotFound(rule_id)
        return self._rules[rule_id]

    def add(self, rule: RecurringRule) -> None:
        if rule.id in self._rules:
            raise ValueError(f"A recurring rule with id {rule.id} already exists")
        self._rules[rule.id] = rule

    def update(self, rule: RecurringRule) -> None:
        if rule.id not in self._rules:
            raise RuleNotFound(rule.id)
        self._rules[rule.id] = rule

    def load(self) -> None:
        loaded: Dict[UUID, RecurringRule] = {}
        for entry in read_items(self._path, ITEMS_KEY, (SCHEMA_VERSION,)) or []:
            rule = _deserialize(entry)
            if rule.id in loaded:
                raise PersistenceError(message=f"Duplicate recurring rule id {rule.id} in {self._path}")
            loaded[rule.id] = rule
        self._rules = loaded

    def save(self) -> None:
        write_items(self._path, SCHEMA_VERSION, ITEMS_KEY, [_serialize(r) for r in self.list_all()])


def _iso(day: Optional[datetime.date]) -> Optional[str]:
    return None if day is None else day.isoformat()


def _serialize(rule: RecurringRule) -> Dict[str, Any]:
    return {
        "id": str(rule.id),
        "type": rule.type.value,
        "amount": str(rule.amount),
        "category": rule.category,
        "description": rule.description,
        "frequency": rule.frequency.value,
        "start_date": rule.start_date.isoformat(),
        "end_date": _iso(rule.end_date),
        "cancelled_on": _iso(rule.cancelled_on),
        "last_generated_date": _iso(rule.last_generated_date),
    }


def _date(value: Any) -> datetime.date:
    if not isinstance(value, str):
        raise TypeError("dates must be ISO strings")
    return datetime.date.fromisoformat(value)


def _optional_date(value: Any) -> Optional[datetime.date]:
    return None if value is None else _date(value)


def _deserialize(entry: Any) -> RecurringRule:
    if not isinstance(entry, dict):
        raise PersistenceError(message="Recurring rule entry must be an object")
    try:
        if not isinstance(entry["amount"], str):
            raise TypeError("amount must be a string")
        for text_field in ("category", "description"):
            if not isinstance(entry[text_field], str):
                raise TypeError(f"{text_field} must be a string")
        rule = RecurringRule(
            id=UUID(entry["id"]),
            type=TransactionType(entry["type"]),
            amount=Decimal(entry["amount"]),
            category=entry["category"],
            description=entry["description"],
            frequency=Frequency(entry["frequency"]),
            start_date=_date(entry["start_date"]),
            end_date=_optional_date(entry.get("end_date")),
            cancelled_on=_optional_date(entry.get("cancelled_on")),
            last_generated_date=_optional_date(entry.get("last_generated_date")),
        )
    except (KeyError, TypeError, ValueError, AttributeError, InvalidOperation) as e:
        raise PersistenceError(message=f"Invalid recurring rule entry: {e!r}") from e
    if not rule.amount.is_finite() or rule.amount <= 0:
        raise PersistenceError(message=f"Recurring rule {rule.id} must have a positive amount")
    if rule.end_date is not None and rule.end_date < rule.start_date:
        raise PersistenceError(message=f"Recurring rule {rule.id} ends before it starts")
    return rule
