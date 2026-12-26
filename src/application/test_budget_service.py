"""Unit tests for BudgetService (F9)."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.application.budget_service import BudgetService
from src.domain.budget import Budget
from src.domain.exceptions import BudgetNotFound, ValidationError
from src.domain.validator import Validator
from src.repository.budget_repository_interface import BudgetRepositoryInterface


@pytest.fixture
def repo() -> MagicMock:
    return MagicMock(spec=BudgetRepositoryInterface)


@pytest.fixture
def service(repo: MagicMock) -> BudgetService:
    return BudgetService(budgets=repo, validator=Validator())


def test_set_budget_validates_stores_and_saves(service: BudgetService, repo: MagicMock) -> None:
    result = service.set_budget(" food ", "450.00")
    assert result == Budget("food", Decimal("450.00"))
    repo.set.assert_called_once_with(result)
    repo.save.assert_called_once()


@pytest.mark.parametrize(
    "category, limit, field",
    [
        ("groceries", "100", "category"),
        ("", "100", "category"),
        ("food", "", "monthly_limit"),
        ("food", "0", "monthly_limit"),
        ("food", "-10", "monthly_limit"),
        ("food", "10.001", "monthly_limit"),
        ("food", "ten", "monthly_limit"),
    ],
)
def test_invalid_input_saves_nothing(service: BudgetService, repo: MagicMock, category, limit, field) -> None:
    with pytest.raises(ValidationError) as exc:
        service.set_budget(category, limit)
    assert exc.value.field == field
    repo.set.assert_not_called()
    repo.save.assert_not_called()


def test_smallest_legal_limit(service: BudgetService) -> None:
    assert service.set_budget("food", "0.01").monthly_limit == Decimal("0.01")


def test_remove_budget_saves(service: BudgetService, repo: MagicMock) -> None:
    service.remove_budget("food")
    repo.remove.assert_called_once_with("food")
    repo.save.assert_called_once()


def test_remove_unknown_budget_propagates_and_does_not_save(service: BudgetService, repo: MagicMock) -> None:
    repo.remove.side_effect = BudgetNotFound("food")
    with pytest.raises(BudgetNotFound):
        service.remove_budget("food")
    repo.save.assert_not_called()


def test_list_budgets_delegates(service: BudgetService, repo: MagicMock) -> None:
    repo.list_all.return_value = [Budget("food", Decimal("1"))]
    assert service.list_budgets() == [Budget("food", Decimal("1"))]
