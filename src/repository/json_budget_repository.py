"""JsonBudgetRepository — budgets stored in data/budgets.json."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List

from src.domain.budget import Budget
from src.domain.exceptions import BudgetNotFound, PersistenceError
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.json_file import read_items, write_items

SCHEMA_VERSION = 1
ITEMS_KEY = "budgets"


class JsonBudgetRepository(BudgetRepositoryInterface):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._budgets: Dict[str, Budget] = {}

    def list_all(self) -> List[Budget]:
        return [self._budgets[c] for c in sorted(self._budgets)]

    def get(self, category: str) -> Budget:
        if category not in self._budgets:
            raise BudgetNotFound(category)
        return self._budgets[category]

    def set(self, budget: Budget) -> None:
        self._budgets[budget.category] = budget

    def remove(self, category: str) -> None:
        if category not in self._budgets:
            raise BudgetNotFound(category)
        del self._budgets[category]

    def load(self) -> None:
        items = read_items(self._path, ITEMS_KEY, (SCHEMA_VERSION,))
        loaded: Dict[str, Budget] = {}
        for entry in items or []:
            budget = _deserialize(entry)
            if budget.category in loaded:
                raise PersistenceError(message=f"Duplicate budget for category '{budget.category}' in {self._path}")
            loaded[budget.category] = budget
        self._budgets = loaded

    def save(self) -> None:
        write_items(self._path, SCHEMA_VERSION, ITEMS_KEY, [_serialize(b) for b in self.list_all()])


def _serialize(budget: Budget) -> Dict[str, Any]:
    return {"category": budget.category, "monthly_limit": str(budget.monthly_limit)}


def _deserialize(entry: Any) -> Budget:
    if not isinstance(entry, dict):
        raise PersistenceError(message="Budget entry must be an object")
    try:
        category = entry["category"]
        limit = Decimal(entry["monthly_limit"])
    except (KeyError, TypeError, ValueError, InvalidOperation) as e:
        raise PersistenceError(message=f"Invalid budget entry: {e!r}") from e
    if not isinstance(category, str) or not isinstance(entry["monthly_limit"], str):
        raise PersistenceError(message="Budget category and monthly_limit must be strings")
    if not limit.is_finite() or limit <= 0:
        raise PersistenceError(message=f"Budget limit for '{category}' must be a positive number")
    return Budget(category=category, monthly_limit=limit)
