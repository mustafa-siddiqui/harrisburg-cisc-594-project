"""Unit tests for BudgetService (F9)."""

from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import uuid4
from unittest.mock import MagicMock

import pytest

from src.application.budget_service import BudgetService
from src.domain.budget import Budget, BudgetReport, BudgetStatus
from src.domain.date_range import DateRange
from src.domain.exceptions import BudgetNotFound, ValidationError
from src.domain.transaction import Transaction, TransactionType
from src.domain.validator import Validator
from src.repository.budget_repository_interface import BudgetRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface


@pytest.fixture
def repo() -> MagicMock:
    return MagicMock(spec=BudgetRepositoryInterface)


@pytest.fixture
def service(repo: MagicMock) -> BudgetService:
    return BudgetService(budgets=repo, transactions=MagicMock(spec=TransactionRepositoryInterface), validator=Validator())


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


# ---------------------------------------------------------------------------
# V1-7: status (F10)
# ---------------------------------------------------------------------------


DAY = datetime.date


def expense(amount: str, category: str, day: datetime.date, type=TransactionType.EXPENSE) -> Transaction:
    return Transaction(id=uuid4(), type=type, amount=Decimal(amount), category=category, description="x", date=day)


def status_service(budgets: dict, txns: list) -> BudgetService:
    budget_repo = MagicMock(spec=BudgetRepositoryInterface)
    budget_repo.list_all.return_value = [Budget(c, Decimal(v)) for c, v in sorted(budgets.items())]
    txn_repo = MagicMock(spec=TransactionRepositoryInterface)
    txn_repo.list_all.return_value = txns
    return BudgetService(budgets=budget_repo, transactions=txn_repo, validator=Validator())


def summary(reports):
    return [(r.category, r.spent, r.status) for r in reports]


class TestMonthlyStatuses:
    def test_counts_only_expenses_in_that_month(self) -> None:
        svc = status_service(
            {"food": "100"},
            [
                expense("30", "food", DAY(2026, 4, 30)),  # previous month
                expense("50", "food", DAY(2026, 5, 1)),
                expense("30", "food", DAY(2026, 5, 31)),
                expense("40", "food", DAY(2026, 6, 1)),  # next month
                expense("999", "food", DAY(2026, 5, 10), type=TransactionType.INCOME),  # income ignored
            ],
        )
        (report,) = svc.statuses(2026, 5)
        assert report == BudgetReport("food", 2026, 5, Decimal("100"), Decimal("80"), BudgetStatus.WARNING)

    def test_same_month_of_another_year_is_excluded(self) -> None:
        svc = status_service({"food": "100"}, [expense("500", "food", DAY(2025, 5, 10))])
        assert summary(svc.statuses(2026, 5)) == [("food", Decimal("0"), BudgetStatus.ON_TRACK)]

    def test_budgeted_categories_first_then_unbudgeted_spending(self) -> None:
        svc = status_service(
            {"housing": "1000", "food": "100"},
            [expense("101", "food", DAY(2026, 5, 2)), expense("12", "entertainment", DAY(2026, 5, 3))],
        )
        assert summary(svc.statuses(2026, 5)) == [
            ("food", Decimal("101"), BudgetStatus.OVER),
            ("housing", Decimal("0"), BudgetStatus.ON_TRACK),
            ("entertainment", Decimal("12"), BudgetStatus.NO_BUDGET),
        ]

    def test_nothing_to_report(self) -> None:
        assert status_service({}, []).statuses(2026, 5) == []

    @pytest.mark.parametrize("month", [0, 13])
    def test_invalid_month(self, month: int) -> None:
        with pytest.raises(ValidationError):
            status_service({}, []).statuses(2026, month)


class TestStatusesForRange:
    TXNS = [
        expense("90", "food", DAY(2026, 4, 2)),
        expense("50", "food", DAY(2026, 5, 31)),
        expense("70", "food", DAY(2026, 6, 20)),
    ]

    def test_partial_months_are_evaluated_as_whole_months(self) -> None:
        # The range covers only 2 days of May and 1 of June, but each month is shown whole (D23).
        svc = status_service({"food": "100"}, self.TXNS)
        reports = svc.statuses_for(DateRange(DAY(2026, 5, 30), DAY(2026, 6, 1)))
        assert [(r.month, r.spent, r.status) for r in reports] == [
            (5, Decimal("50"), BudgetStatus.ON_TRACK),
            (6, Decimal("70"), BudgetStatus.ON_TRACK),
        ]

    def test_range_crossing_a_year(self) -> None:
        svc = status_service({"food": "100"}, [])
        reports = svc.statuses_for(DateRange(DAY(2026, 12, 15), DAY(2027, 1, 15)))
        assert [(r.year, r.month) for r in reports] == [(2026, 12), (2027, 1)]

    def test_open_ends_use_transaction_dates(self) -> None:
        svc = status_service({"food": "100"}, self.TXNS)
        assert [r.month for r in svc.statuses_for(DateRange())] == [4, 5, 6]
        assert [r.month for r in svc.statuses_for(DateRange(start=DAY(2026, 5, 1)))] == [5, 6]
        assert [r.month for r in svc.statuses_for(DateRange(end=DAY(2026, 4, 30)))] == [4]

    def test_open_range_without_transactions_is_empty(self) -> None:
        assert status_service({"food": "100"}, []).statuses_for(DateRange()) == []
