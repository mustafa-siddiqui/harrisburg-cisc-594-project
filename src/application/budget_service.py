"""BudgetService — create, replace, and remove monthly budgets (F9)."""

from __future__ import annotations

from typing import List

from src.domain.budget import Budget
from src.domain.exceptions import ValidationError
from src.domain.validator import Validator
from src.repository.budget_repository_interface import BudgetRepositoryInterface


class BudgetService:
    def __init__(self, budgets: BudgetRepositoryInterface, validator: Validator) -> None:
        self._budgets = budgets
        self._validator = validator

    def list_budgets(self) -> List[Budget]:
        return self._budgets.list_all()

    def set_budget(self, category: str, monthly_limit: str) -> Budget:
        """Create or replace the budget for ``category``, then save.

        The limit follows the same rules as a transaction amount: a positive
        number with at most 2 decimal places.

        Raises:
            ValidationError: field "category" or "monthly_limit".
        """
        valid_category = self._validator.validate_category(category)
        try:
            limit = self._validator.validate_amount(monthly_limit)
        except ValidationError as e:
            raise ValidationError(field="monthly_limit", message=e.message) from e
        budget = Budget(category=valid_category, monthly_limit=limit)
        self._budgets.set(budget)
        self._budgets.save()
        return budget

    def remove_budget(self, category: str) -> None:
        """Remove the category's budget, then save.

        Raises:
            BudgetNotFound: if the category has no budget.
        """
        self._budgets.remove(category)
        self._budgets.save()
