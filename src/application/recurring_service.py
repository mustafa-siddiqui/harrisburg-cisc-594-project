"""RecurringService — create, cancel, and generate recurring transactions (F11).

Generation must never create a duplicate or skip an occurrence, even if the
app stops between its two file writes (risk R1). Two safeguards (v1 plan §5):

1. Predictable ids: a generated transaction's id is
   uuid5(rule id, occurrence date), and an id that already exists is skipped.
2. Write order: transactions are saved first, then the rules'
   last_generated_date. After a crash in between, the next run finds the
   existing ids, skips them, and then records the progress.

last_generated_date is what stops a deleted transaction from coming back:
occurrences on or before it are never generated again.
"""

from __future__ import annotations

import datetime
import uuid
from typing import List, Optional
from uuid import UUID

from src.domain.clock import Clock
from src.domain.exceptions import ValidationError
from src.domain.recurring_rule import Frequency, RecurringRule, occurrences
from src.domain.transaction import Transaction
from src.domain.validator import Validator
from src.repository.recurring_rule_repository_interface import RecurringRuleRepositoryInterface
from src.repository.transaction_repository_interface import TransactionRepositoryInterface


def occurrence_id(rule_id: UUID, day: datetime.date) -> UUID:
    """The id of the transaction a rule generates for ``day``. Always the same."""
    return uuid.uuid5(rule_id, day.isoformat())


class RecurringService:
    def __init__(
        self,
        rules: RecurringRuleRepositoryInterface,
        transactions: TransactionRepositoryInterface,
        validator: Validator,
        clock: Clock,
    ) -> None:
        self._rules = rules
        self._transactions = transactions
        self._validator = validator
        self._clock = clock

    def list_rules(self) -> List[RecurringRule]:
        return self._rules.list_all()

    def draft(
        self,
        *,
        type: str,
        amount: str,
        category: str,
        description: str,
        frequency: str,
        start_date: str,
        end_date: Optional[str] = None,
    ) -> RecurringRule:
        """Validate the form input and return a new, unsaved rule.

        Raises:
            ValidationError: for any invalid field; field names match the
                arguments ("frequency", "start_date", "end_date", ...).
        """
        txn_type = self._validator.validate_type(type)
        valid_amount = self._validator.validate_amount(amount)
        valid_category = self._validator.validate_category(category)
        valid_description = self._validator.validate_description(description)
        try:
            valid_frequency = Frequency(frequency.strip().lower() if isinstance(frequency, str) else frequency)
        except ValueError:
            raise ValidationError(field="frequency", message="must be 'monthly' or 'weekly'") from None
        start = self._date("start_date", start_date)
        end = None if end_date in (None, "") else self._date("end_date", end_date)
        if end is not None and end < start:
            raise ValidationError(field="end_date", message="must not be before the start date")
        return RecurringRule(
            id=uuid.uuid4(),
            type=txn_type,
            amount=valid_amount,
            category=valid_category,
            description=valid_description,
            frequency=valid_frequency,
            start_date=start,
            end_date=end,
        )

    def due_dates(self, rule: RecurringRule) -> List[datetime.date]:
        """Dates the rule would generate now (through today). Empty if cancelled."""
        if rule.is_cancelled:
            return []
        return occurrences(rule, rule.last_generated_date, self._clock.today())

    def preview(self, rule: RecurringRule) -> int:
        """How many transactions creating (or running) this rule would add now (D18)."""
        return len(self.due_dates(rule))

    def create(self, rule: RecurringRule) -> List[Transaction]:
        """Save a drafted rule, then generate what is already due.

        Returns the transactions created, which is preview(rule) of them.
        """
        self._rules.add(rule)
        self._rules.save()
        return self.generate_due()

    def cancel(self, rule_id: UUID) -> RecurringRule:
        """Stop a rule permanently (D15). Its existing transactions stay.

        Raises:
            RuleNotFound: unknown id.
            ValidationError: the rule is already cancelled.
        """
        rule = self._rules.get(rule_id)
        if rule.is_cancelled:
            raise ValidationError(field="rule", message="is already cancelled")
        cancelled = rule.cancelled(self._clock.today())
        self._rules.update(cancelled)
        self._rules.save()
        return cancelled

    def generate_due(self) -> List[Transaction]:
        """Create every transaction due through today. Writes only if something is due.

        Safe to call on every Streamlit rerun, after a restart, after a long
        gap, after a crash between the two writes, and if the system date
        moves backward (nothing is due before last_generated_date).
        """
        existing = {t.id for t in self._transactions.list_all()}
        created: List[Transaction] = []
        progressed: List[RecurringRule] = []

        for rule in self._rules.list_all():
            dates = self.due_dates(rule)
            if not dates:
                continue
            for day in dates:
                txn_id = occurrence_id(rule.id, day)
                if txn_id in existing:
                    continue  # created by a run that stopped before saving the rule
                txn = Transaction(
                    id=txn_id,
                    type=rule.type,
                    amount=rule.amount,
                    category=rule.category,
                    description=rule.description,
                    date=day,
                    source_rule_id=rule.id,
                )
                self._transactions.add(txn)
                existing.add(txn_id)
                created.append(txn)
            progressed.append(rule.with_last_generated(dates[-1]))

        if created:
            self._transactions.save()  # 1. transactions first ...
        if progressed:
            for rule in progressed:
                self._rules.update(rule)
            self._rules.save()  # 2. ... then progress
        return created

    def _date(self, field: str, value: str) -> datetime.date:
        try:
            return self._validator.validate_date(value)
        except ValidationError as e:
            raise ValidationError(field=field, message=e.message) from e
