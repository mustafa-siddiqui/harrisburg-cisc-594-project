"""Unit tests for Validator (F6).

v0 shipped this file empty; these tests cover every rule of the real
validator, including the two-decimal-place rule added in v1.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import UUID

import pytest

from src.domain.categories import ALLOWED_CATEGORIES
from src.domain.exceptions import ValidationError
from src.domain.transaction import TransactionType
from src.domain.validator import MAX_DECIMAL_PLACES, Validator


@pytest.fixture
def validator() -> Validator:
    return Validator()


def assert_rejected(func, value, field: str) -> None:
    with pytest.raises(ValidationError) as exc:
        func(value)
    assert exc.value.field == field


class TestValidateAmount:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("0.01", Decimal("0.01")),  # smallest legal amount
            ("1", Decimal("1")),
            ("42.5", Decimal("42.5")),
            ("42.50", Decimal("42.50")),
            ("999999999999.99", Decimal("999999999999.99")),
            ("1E+3", Decimal("1000")),  # exponent notation is still whole units
        ],
    )
    def test_accepts_positive_amounts_with_at_most_two_decimals(
        self, validator: Validator, raw: str, expected: Decimal
    ) -> None:
        assert validator.validate_amount(raw) == expected

    @pytest.mark.parametrize("raw", ["0.001", "10.999", "42.505", "1E-3"])
    def test_rejects_more_than_two_decimal_places(self, validator: Validator, raw: str) -> None:
        with pytest.raises(ValidationError) as exc:
            validator.validate_amount(raw)
        assert exc.value.field == "amount"
        assert "decimal places" in exc.value.message

    def test_trailing_zero_beyond_two_places_is_rejected(self, validator: Validator) -> None:
        """'10.000' is numerically whole, but the input itself has three decimal places."""
        assert_rejected(validator.validate_amount, "10.000", "amount")

    @pytest.mark.parametrize("raw", ["0", "0.00", "-0.01", "-5"])
    def test_rejects_zero_and_negative(self, validator: Validator, raw: str) -> None:
        assert_rejected(validator.validate_amount, raw, "amount")

    @pytest.mark.parametrize("raw", ["", "   ", "abc", "12,50", "$5", "NaN", "Infinity", "-Infinity"])
    def test_rejects_non_numeric_and_non_finite(self, validator: Validator, raw: str) -> None:
        assert_rejected(validator.validate_amount, raw, "amount")

    @pytest.mark.parametrize("raw", ["abc", "12,50", "$5"])
    def test_non_numeric_message_has_no_python_internals(self, validator: Validator, raw: str) -> None:
        """DEF-3: the message is plain text, without the underlying exception."""
        with pytest.raises(ValidationError) as exc:
            validator.validate_amount(raw)
        assert exc.value.message == "not a valid decimal"

    @pytest.mark.parametrize("raw", [None, 5, 5.0, Decimal("5")])
    def test_rejects_non_string_input(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_amount, raw, "amount")

    def test_limit_constant_is_two(self) -> None:
        assert MAX_DECIMAL_PLACES == 2


class TestValidateCategory:
    @pytest.mark.parametrize("category", ALLOWED_CATEGORIES)
    def test_accepts_every_allowed_category(self, validator: Validator, category: str) -> None:
        assert validator.validate_category(category) == category

    def test_strips_surrounding_whitespace(self, validator: Validator) -> None:
        assert validator.validate_category("  food  ") == "food"

    @pytest.mark.parametrize("raw", ["", "   ", "groceries", "Food", None, 3])
    def test_rejects_empty_unknown_or_non_string(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_category, raw, "category")

    def test_custom_category_list_is_respected(self) -> None:
        v = Validator(allowed_categories=["a", "b"])
        assert v.validate_category("a") == "a"
        assert_rejected(v.validate_category, "food", "category")

    def test_default_list_is_the_fixed_category_list(self) -> None:
        assert len(ALLOWED_CATEGORIES) == 10
        assert Validator().validate_category("education") == "education"


class TestValidateDescription:
    def test_strips_and_returns(self, validator: Validator) -> None:
        assert validator.validate_description("  Groceries ") == "Groceries"

    @pytest.mark.parametrize("raw", ["", "   ", None, 7])
    def test_rejects_empty_or_non_string(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_description, raw, "description")


class TestValidateDate:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("2026-04-15", datetime.date(2026, 4, 15)),
            ("2028-02-29", datetime.date(2028, 2, 29)),  # leap day
            ("2099-12-31", datetime.date(2099, 12, 31)),  # future dates allowed
        ],
    )
    def test_accepts_iso_dates(self, validator: Validator, raw: str, expected) -> None:
        assert validator.validate_date(raw) == expected

    @pytest.mark.parametrize("raw", ["2027-02-29", "2026-13-01", "04/15/2026", "", "today", None])
    def test_rejects_invalid_dates(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_date, raw, "date")

    @pytest.mark.parametrize("raw", ["2027-02-29", "04/15/2026", "today"])
    def test_invalid_date_message_has_no_python_internals(self, validator: Validator, raw: str) -> None:
        """DEF-3: the message is plain text, without the underlying exception."""
        with pytest.raises(ValidationError) as exc:
            validator.validate_date(raw)
        assert exc.value.message == "must be in YYYY-MM-DD format"


class TestValidateType:
    def test_accepts_income_and_expense(self, validator: Validator) -> None:
        assert validator.validate_type("income") is TransactionType.INCOME
        assert validator.validate_type("expense") is TransactionType.EXPENSE

    @pytest.mark.parametrize("raw", ["Income", "EXPENSE", "transfer", "", None])
    def test_rejects_other_values(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_type, raw, "type")


class TestValidateId:
    def test_accepts_uuid_string(self, validator: Validator) -> None:
        raw = "550e8400-e29b-41d4-a716-446655440000"
        assert validator.validate_id(raw) == UUID(raw)

    @pytest.mark.parametrize("raw", ["not-a-uuid", "", None, 12])
    def test_rejects_invalid(self, validator: Validator, raw) -> None:
        assert_rejected(validator.validate_id, raw, "id")
