"""Unit tests for Ledger."""

from __future__ import annotations

import datetime
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from src.application.ledger import Ledger
from src.domain.exceptions import ValidationError
from src.domain.transaction import Transaction, TransactionType
from src.domain.validator import Validator
from src.repository.transaction_repository_interface import (
    TransactionRepositoryInterface,
)


@pytest.fixture
def mock_repo() -> MagicMock:
    """A mock TransactionRepositoryInterface for isolating Ledger from real I/O."""
    return MagicMock(spec=TransactionRepositoryInterface)


@pytest.fixture
def mock_validator() -> MagicMock:
    """A mock Validator with default 'happy path' return values."""
    v = MagicMock(spec=Validator)
    v.validate_type.return_value = TransactionType.EXPENSE
    v.validate_amount.return_value = Decimal("42.50")
    v.validate_category.return_value = "food"
    v.validate_description.return_value = "Groceries"
    v.validate_date.return_value = datetime.date(2026, 4, 27)
    return v


@pytest.fixture
def ledger(mock_repo: MagicMock, mock_validator: MagicMock) -> Ledger:
    return Ledger(repo=mock_repo, validator=mock_validator)


class TestRecordHappyPath:
    def test_record_returns_transaction(self, ledger: Ledger) -> None:
        """record() returns a Transaction object."""
        result = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        assert isinstance(result, Transaction)

    def test_record_populates_validated_fields(self, ledger: Ledger) -> None:
        """The returned Transaction carries the validator's normalized output, not the raw input."""
        result = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        assert result.type == TransactionType.EXPENSE
        assert result.amount == Decimal("42.50")
        assert result.category == "food"
        assert result.description == "Groceries"
        assert result.date == datetime.date(2026, 4, 27)

    def test_record_generates_uuid(self, ledger: Ledger) -> None:
        """record() generates a fresh UUID server-side; the caller doesn't supply one."""
        result = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        assert isinstance(result.id, UUID)

    def test_record_generates_unique_uuids(self, ledger: Ledger) -> None:
        """Two consecutive record() calls produce distinct UUIDs."""
        a = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        b = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        assert a.id != b.id


class TestRecordValidatorInteraction:
    def test_record_calls_each_validator(
        self, ledger: Ledger, mock_validator: MagicMock
    ) -> None:
        """record() invokes every validator method exactly once."""
        ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        mock_validator.validate_type.assert_called_once_with("expense")
        mock_validator.validate_amount.assert_called_once_with("42.50")
        mock_validator.validate_category.assert_called_once_with("food")
        mock_validator.validate_description.assert_called_once_with("Groceries")
        mock_validator.validate_date.assert_called_once_with("2026-04-27")

    def test_record_propagates_validation_error_from_amount(
        self, ledger: Ledger, mock_validator: MagicMock
    ) -> None:
        """A ValidationError raised by the validator surfaces unchanged from record()."""
        mock_validator.validate_amount.side_effect = ValidationError(
            field="amount", message="must be positive"
        )
        with pytest.raises(ValidationError) as exc_info:
            ledger.record(
                type="expense",
                amount="-10",
                category="food",
                description="Groceries",
                date="2026-04-27",
            )
        assert exc_info.value.field == "amount"

    def test_record_propagates_validation_error_from_type(
        self, ledger: Ledger, mock_validator: MagicMock
    ) -> None:
        """A ValidationError on the type field also propagates."""
        mock_validator.validate_type.side_effect = ValidationError(
            field="type", message="invalid"
        )
        with pytest.raises(ValidationError) as exc_info:
            ledger.record(
                type="bogus",
                amount="42.50",
                category="food",
                description="Groceries",
                date="2026-04-27",
            )
        assert exc_info.value.field == "type"

    def test_record_does_not_persist_on_validation_failure(
        self, ledger: Ledger, mock_validator: MagicMock, mock_repo: MagicMock
    ) -> None:
        """If validation fails, repo.add() and repo.save() are never called (no partial writes)."""
        mock_validator.validate_amount.side_effect = ValidationError(
            field="amount", message="must be positive"
        )
        with pytest.raises(ValidationError):
            ledger.record(
                type="expense",
                amount="-10",
                category="food",
                description="Groceries",
                date="2026-04-27",
            )
        mock_repo.add.assert_not_called()
        mock_repo.save.assert_not_called()


class TestRecordRepositoryInteraction:
    def test_record_calls_add_then_save(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """add() is called before save() (order matters: nothing persists without add() first)."""
        ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        # Verify both were called and in the correct order
        assert mock_repo.method_calls[0][0] == "add"
        assert mock_repo.method_calls[1][0] == "save"

    def test_record_passes_built_transaction_to_add(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """The Transaction passed to add() is the same one returned by record()."""
        result = ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        added_txn = mock_repo.add.call_args[0][0]
        assert added_txn is result

    def test_record_calls_save_exactly_once(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """save() is called exactly once per record() (no double-saves)."""
        ledger.record(
            type="expense",
            amount="42.50",
            category="food",
            description="Groceries",
            date="2026-04-27",
        )
        mock_repo.save.assert_called_once()


class TestLedgerGet:
    def test_get_returns_transaction_when_found(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """get() returns whatever the repository returns for the given UUID."""
        txn_id = UUID("12345678-1234-5678-1234-567812345678")
        expected = Transaction(
            id=txn_id,
            type=TransactionType.EXPENSE,
            amount=Decimal("42.50"),
            category="food",
            description="Groceries",
            date=datetime.date(2026, 4, 27),
        )
        mock_repo.get.return_value = expected

        result = ledger.get(txn_id)

        assert result is expected
        mock_repo.get.assert_called_once_with(txn_id)

    def test_get_rejects_non_uuid_input(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """Ledger.get() expects a UUID; passing a string raises ValidationError defensively."""
        with pytest.raises(ValidationError) as exc_info:
            ledger.get("12345678-1234-5678-1234-567812345678")  # type: ignore[arg-type]
        assert exc_info.value.field == "id"
        mock_repo.get.assert_not_called()


class TestLedgerDelete:
    def test_delete_removes_transaction_and_saves(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """delete() forwards the UUID to the repo and persists the change."""
        txn_id = UUID("12345678-1234-5678-1234-567812345678")

        ledger.delete(txn_id)

        mock_repo.delete.assert_called_once_with(txn_id)
        mock_repo.save.assert_called_once()

    def test_delete_calls_delete_before_save(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """Order matters: the repo's delete() is invoked before save()."""
        txn_id = UUID("12345678-1234-5678-1234-567812345678")

        ledger.delete(txn_id)

        assert mock_repo.method_calls[0][0] == "delete"
        assert mock_repo.method_calls[1][0] == "save"

    def test_delete_rejects_non_uuid_input(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """Ledger.delete() expects a UUID; passing a string raises ValidationError defensively."""
        with pytest.raises(ValidationError) as exc_info:
            ledger.delete("12345678-1234-5678-1234-567812345678")  # type: ignore[arg-type]
        assert exc_info.value.field == "id"
        mock_repo.delete.assert_not_called()
        mock_repo.save.assert_not_called()

class TestLedgerListAll:
    def test_list_all_returns_transactions_from_repository(
        self, ledger: Ledger, mock_repo: MagicMock
    ) -> None:
        """list_all() returns whatever the repository returns."""
        txn_id = UUID("12345678-1234-5678-1234-567812345678")
        expected = [
            Transaction(
                id=txn_id,
                type=TransactionType.EXPENSE,
                amount=Decimal("42.50"),
                category="food",
                description="Groceries",
                date=datetime.date(2026, 4, 27),
            )
        ]
        mock_repo.list_all.return_value = expected

        result = ledger.list_all()

        assert result is expected
        mock_repo.list_all.assert_called_once_with()

# ---------------------------------------------------------------------------
# v1 (V1-4): update (F12)
# ---------------------------------------------------------------------------

EDIT = dict(type="income", amount="99.99", category="salary", description="Bonus", date="2026-06-01")


def _existing(source_rule_id=None) -> Transaction:
    return Transaction(
        id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal("10.00"), category="food",
        description="Lunch", date=datetime.date(2026, 5, 1), source_rule_id=source_rule_id,
    )


class TestLedgerUpdate:
    @pytest.fixture
    def repo(self) -> MagicMock:
        return MagicMock(spec=TransactionRepositoryInterface)

    @pytest.fixture
    def ledger(self, repo: MagicMock) -> Ledger:
        return Ledger(repo=repo, validator=Validator())

    def test_update_replaces_every_field_and_saves(self, ledger: Ledger, repo: MagicMock) -> None:
        existing = _existing()
        repo.get.return_value = existing
        result = ledger.update(existing.id, **EDIT)

        assert result.id == existing.id
        assert result.type is TransactionType.INCOME
        assert result.amount == Decimal("99.99")
        assert (result.category, result.description, result.date) == ("salary", "Bonus", datetime.date(2026, 6, 1))
        repo.update.assert_called_once_with(result)
        repo.save.assert_called_once()

    def test_update_keeps_link_to_recurring_rule(self, ledger: Ledger, repo: MagicMock) -> None:
        rule_id = uuid4()
        repo.get.return_value = _existing(source_rule_id=rule_id)
        assert ledger.update(repo.get.return_value.id, **EDIT).source_rule_id == rule_id

    def test_update_saves_after_updating(self, ledger: Ledger, repo: MagicMock) -> None:
        repo.get.return_value = _existing()
        calls = MagicMock()
        calls.attach_mock(repo.update, "update")
        calls.attach_mock(repo.save, "save")
        ledger.update(repo.get.return_value.id, **EDIT)
        assert [c[0] for c in calls.mock_calls] == ["update", "save"]

    @pytest.mark.parametrize(
        "field, bad",
        [("type", "transfer"), ("amount", "-1"), ("amount", "1.005"), ("category", "groceries"),
         ("description", "  "), ("date", "2026-02-30")],
    )
    def test_invalid_field_changes_nothing(self, ledger: Ledger, repo: MagicMock, field, bad) -> None:
        repo.get.return_value = _existing()
        with pytest.raises(ValidationError) as exc:
            ledger.update(repo.get.return_value.id, **{**EDIT, field: bad})
        assert exc.value.field == field
        repo.update.assert_not_called()
        repo.save.assert_not_called()

    def test_unknown_id_propagates_not_found(self, ledger: Ledger, repo: MagicMock) -> None:
        from src.domain.exceptions import TransactionNotFound

        repo.get.side_effect = TransactionNotFound(uuid4())
        with pytest.raises(TransactionNotFound):
            ledger.update(uuid4(), **EDIT)
        repo.update.assert_not_called()

    def test_rejects_non_uuid_id(self, ledger: Ledger, repo: MagicMock) -> None:
        with pytest.raises(ValidationError):
            ledger.update("not-a-uuid", **EDIT)  # type: ignore[arg-type]
        repo.get.assert_not_called()


class TestLedgerListAllWithPeriod:
    """v1 (V1-5): Ledger.list_all(period) (F13)."""

    def test_filters_by_inclusive_range(self) -> None:
        from src.domain.date_range import DateRange

        repo = MagicMock(spec=TransactionRepositoryInterface)
        days = [datetime.date(2026, 4, 30), datetime.date(2026, 5, 1), datetime.date(2026, 5, 31), datetime.date(2026, 6, 1)]
        repo.list_all.return_value = [
            Transaction(id=uuid4(), type=TransactionType.EXPENSE, amount=Decimal("1"), category="food",
                        description="x", date=d)
            for d in days
        ]
        ledger = Ledger(repo=repo, validator=Validator())
        may = DateRange(datetime.date(2026, 5, 1), datetime.date(2026, 5, 31))
        assert [t.date for t in ledger.list_all(may)] == days[1:3]
        assert ledger.list_all() == repo.list_all.return_value
