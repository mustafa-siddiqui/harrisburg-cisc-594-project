"""Tests for RecurringService (F11), using real JSON files and a fixed clock.

Covers the V1-9 list: run twice, long gap, failure between the two file
writes, deleted and edited occurrences, cancelled rule, system date moved
backward, and preview count equal to the number created.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from src.application.ledger import Ledger
from src.application.recurring_service import RecurringService, occurrence_id
from src.domain.clock import FixedClock
from src.domain.exceptions import PersistenceError, RuleNotFound, ValidationError
from src.domain.recurring_rule import Frequency, describe_schedule, next_occurrence
from src.domain.validator import Validator
from src.repository.json_recurring_rule_repository import JsonRecurringRuleRepository
from src.repository.json_transaction_repository import JsonTransactionRepository

D = datetime.date

RENT = dict(type="expense", amount="1200.00", category="housing", description="Rent", frequency="monthly")


class World:
    """The app's files plus a service rebuilt from them, like each Streamlit rerun."""

    def __init__(self, folder: Path, today: datetime.date) -> None:
        self.folder = folder
        self.clock = FixedClock(today)

    def service(self) -> RecurringService:
        txns = JsonTransactionRepository(self.folder / "transactions.json")
        txns.load()
        rules = JsonRecurringRuleRepository(self.folder / "recurring_rules.json")
        rules.load()
        self.txns, self.rules = txns, rules
        return RecurringService(rules=rules, transactions=txns, validator=Validator(), clock=self.clock)

    def stored_transactions(self):
        repo = JsonTransactionRepository(self.folder / "transactions.json")
        repo.load()
        return repo.list_all()

    def stored_rules(self):
        repo = JsonRecurringRuleRepository(self.folder / "recurring_rules.json")
        repo.load()
        return repo.list_all()


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path, D(2026, 5, 15))


def create(world: World, **overrides):
    svc = world.service()
    rule = svc.draft(**{**RENT, "start_date": "2026-05-01", **overrides})
    return rule, svc.create(rule)


class TestDraft:
    def test_valid_draft_is_not_saved(self, world) -> None:
        svc = world.service()
        rule = svc.draft(**RENT, start_date="2026-01-31", end_date="2026-12-31")
        assert (rule.amount, rule.frequency, rule.start_date, rule.end_date) == (
            Decimal("1200.00"), Frequency.MONTHLY, D(2026, 1, 31), D(2026, 12, 31))
        assert rule.last_generated_date is None and not rule.is_cancelled
        assert world.stored_rules() == []

    @pytest.mark.parametrize("end", [None, ""])
    def test_end_date_is_optional(self, world, end) -> None:
        assert world.service().draft(**RENT, start_date="2026-01-01", end_date=end).end_date is None

    @pytest.mark.parametrize(
        "change, field",
        [
            ({"frequency": "daily"}, "frequency"),
            ({"frequency": None}, "frequency"),
            ({"start_date": "2026-02-30"}, "start_date"),
            ({"end_date": "tomorrow"}, "end_date"),
            ({"end_date": "2026-04-30"}, "end_date"),  # before the start
            ({"amount": "0"}, "amount"),
            ({"amount": "1.001"}, "amount"),
            ({"category": "rent"}, "category"),
            ({"description": ""}, "description"),
            ({"type": "transfer"}, "type"),
        ],
    )
    def test_invalid_input(self, world, change, field) -> None:
        args = {**RENT, "start_date": "2026-05-01", **change}
        with pytest.raises(ValidationError) as exc:
            world.service().draft(**args)
        assert exc.value.field == field

    def test_frequency_is_case_insensitive(self, world) -> None:
        assert world.service().draft(**{**RENT, "frequency": " Weekly "}, start_date="2026-05-01").frequency is Frequency.WEEKLY


class TestCreate:
    def test_past_start_creates_every_missed_occurrence(self, world) -> None:
        svc = world.service()
        rule = svc.draft(**RENT, start_date="2025-12-31")
        assert svc.preview(rule) == 5  # Dec 31, Jan 31, Feb 28, Mar 31, Apr 30
        created = svc.create(rule)
        assert [t.date for t in created] == [D(2025, 12, 31), D(2026, 1, 31), D(2026, 2, 28), D(2026, 3, 31), D(2026, 4, 30)]
        assert all(t.source_rule_id == rule.id and t.amount == Decimal("1200.00") for t in created)
        assert len(world.stored_transactions()) == 5
        assert world.stored_rules()[0].last_generated_date == D(2026, 4, 30)

    def test_start_today_creates_one(self, world) -> None:
        _, created = create(world, start_date="2026-05-15")
        assert [t.date for t in created] == [D(2026, 5, 15)]

    def test_future_start_creates_nothing_yet(self, world) -> None:
        rule, created = create(world, start_date="2026-06-01")
        assert created == []
        assert world.stored_transactions() == []
        assert world.stored_rules() == [rule]

    def test_generated_ids_are_predictable(self, world) -> None:
        rule, created = create(world, start_date="2026-04-01")
        assert [t.id for t in created] == [occurrence_id(rule.id, D(2026, 4, 1)), occurrence_id(rule.id, D(2026, 5, 1))]
        assert occurrence_id(rule.id, D(2026, 4, 1)) == occurrence_id(rule.id, D(2026, 4, 1))
        assert occurrence_id(rule.id, D(2026, 4, 1)) != occurrence_id(uuid4(), D(2026, 4, 1))


class TestGenerateDue:
    def test_running_twice_adds_nothing_the_second_time(self, world) -> None:
        create(world, start_date="2026-01-01")
        before = (world.folder / "transactions.json").read_bytes()
        assert world.service().generate_due() == []
        assert world.service().generate_due() == []
        assert (world.folder / "transactions.json").read_bytes() == before

    def test_nothing_due_writes_nothing(self, world) -> None:
        create(world, start_date="2026-01-01")
        txn_mtime = (world.folder / "transactions.json").stat().st_mtime_ns
        rule_mtime = (world.folder / "recurring_rules.json").stat().st_mtime_ns
        world.service().generate_due()
        assert (world.folder / "transactions.json").stat().st_mtime_ns == txn_mtime
        assert (world.folder / "recurring_rules.json").stat().st_mtime_ns == rule_mtime

    def test_next_day_creates_only_the_new_occurrence(self, world) -> None:
        create(world, **{**RENT, "frequency": "weekly"}, start_date="2026-05-01")  # Fridays: 1, 8, 15
        world.clock.set_today(D(2026, 5, 22))
        assert [t.date for t in world.service().generate_due()] == [D(2026, 5, 22)]
        assert len(world.stored_transactions()) == 4

    def test_long_gap_catches_up(self, world) -> None:
        create(world, **{**RENT, "frequency": "weekly"}, start_date="2026-05-01")
        world.clock.set_today(D(2028, 5, 15))  # app not opened for two years
        created = world.service().generate_due()
        # Fridays after 2026-05-15 through 2028-05-12: 728 days / 7 = 104.
        assert len(created) == 104
        dates = [t.date for t in world.stored_transactions()]
        assert len(dates) == len(set(dates)) == 107
        assert dates[-1] == D(2028, 5, 12)

    def test_end_date_stops_generation(self, world) -> None:
        create(world, start_date="2026-01-10", end_date="2026-08-10")
        world.clock.set_today(D(2027, 1, 1))
        world.service().generate_due()
        assert [t.date.month for t in world.stored_transactions()] == [1, 2, 3, 4, 5, 6, 7, 8]

    def test_failure_between_the_two_writes_causes_no_duplicates(self, world, monkeypatch) -> None:
        rule, _ = create(world, start_date="2026-05-01")
        world.clock.set_today(D(2026, 8, 15))

        svc = world.service()
        real_save = world.rules.save

        def crash() -> None:
            raise PersistenceError("simulated crash after the transactions were saved")

        monkeypatch.setattr(world.rules, "save", crash)
        with pytest.raises(PersistenceError):
            svc.generate_due()
        assert len(world.stored_transactions()) == 4  # May + Jun, Jul, Aug were saved ...
        assert world.stored_rules()[0].last_generated_date == D(2026, 5, 1)  # ... but progress was not
        monkeypatch.setattr(world.rules, "save", real_save)

        assert world.service().generate_due() == []  # the next run skips the existing ids
        dates = [t.date for t in world.stored_transactions()]
        assert dates == [D(2026, 5, 1), D(2026, 6, 1), D(2026, 7, 1), D(2026, 8, 1)]
        assert world.stored_rules()[0].last_generated_date == D(2026, 8, 1)

    def test_failure_saving_transactions_saves_no_progress(self, world, monkeypatch) -> None:
        create(world, start_date="2026-05-01")
        world.clock.set_today(D(2026, 6, 1))
        svc = world.service()
        monkeypatch.setattr(world.txns, "save", lambda: (_ for _ in ()).throw(PersistenceError("disk full")))
        with pytest.raises(PersistenceError):
            svc.generate_due()
        assert world.stored_rules()[0].last_generated_date == D(2026, 5, 1)
        assert [t.date for t in world.service().generate_due()] == [D(2026, 6, 1)]  # caught up later

    def test_deleted_occurrence_does_not_come_back(self, world) -> None:
        _, created = create(world, start_date="2026-03-01")
        world.service()
        Ledger(repo=world.txns, validator=Validator()).delete(created[1].id)
        world.clock.set_today(D(2026, 6, 1))
        world.service().generate_due()
        assert [t.date for t in world.stored_transactions()] == [D(2026, 3, 1), D(2026, 5, 1), D(2026, 6, 1)]

    def test_edited_occurrence_is_not_duplicated_or_reverted(self, world) -> None:
        _, created = create(world, start_date="2026-05-01")
        world.service()
        Ledger(repo=world.txns, validator=Validator()).update(
            created[0].id, type="expense", amount="1250.00", category="housing", description="Rent (late fee)", date="2026-05-03")
        world.clock.set_today(D(2026, 6, 1))
        world.service().generate_due()
        stored = world.stored_transactions()
        assert [(t.date, t.amount) for t in stored] == [(D(2026, 5, 3), Decimal("1250.00")), (D(2026, 6, 1), Decimal("1200.00"))]

    def test_edited_and_not_yet_recorded_occurrence_is_skipped(self, world, monkeypatch) -> None:
        """After a crash, an existing id is skipped even if the user edited that transaction."""
        rule, _ = create(world, start_date="2026-05-01")
        world.clock.set_today(D(2026, 6, 1))
        svc = world.service()
        with monkeypatch.context() as patch:
            patch.setattr(world.rules, "save", lambda: (_ for _ in ()).throw(PersistenceError("crash")))
            with pytest.raises(PersistenceError):
                svc.generate_due()
        world.service()
        Ledger(repo=world.txns, validator=Validator()).update(
            occurrence_id(rule.id, D(2026, 6, 1)), type="expense", amount="1.00", category="housing", description="Edited", date="2026-06-02")
        world.service().generate_due()
        assert [(t.date, t.amount) for t in world.stored_transactions()][-1] == (D(2026, 6, 2), Decimal("1.00"))
        assert len(world.stored_transactions()) == 2

    def test_system_date_moved_backward(self, world) -> None:
        create(world, start_date="2026-03-01")
        world.clock.set_today(D(2026, 1, 1))
        assert world.service().generate_due() == []
        assert world.stored_rules()[0].last_generated_date == D(2026, 5, 1)  # never moves back
        world.clock.set_today(D(2026, 6, 1))
        assert [t.date for t in world.service().generate_due()] == [D(2026, 6, 1)]
        assert len(world.stored_transactions()) == 4

    def test_several_rules_at_once(self, world) -> None:
        create(world, start_date="2026-05-01")
        create(world, type="income", amount="2000", category="salary", description="Pay", frequency="weekly", start_date="2026-05-08")
        world.clock.set_today(D(2026, 6, 5))
        created = world.service().generate_due()
        assert sorted((t.category, t.date) for t in created) == [
            ("housing", D(2026, 6, 1)), ("salary", D(2026, 5, 22)), ("salary", D(2026, 5, 29)), ("salary", D(2026, 6, 5))]


class TestPreviewMatchesCreated:
    @pytest.mark.parametrize("start, frequency", [
        ("2024-02-29", "monthly"), ("2025-12-31", "monthly"), ("2026-01-15", "weekly"),
        ("2026-05-15", "weekly"), ("2026-05-16", "monthly"),
    ])
    def test_preview_count_equals_number_created(self, world, start, frequency) -> None:
        svc = world.service()
        rule = svc.draft(**{**RENT, "frequency": frequency}, start_date=start)
        expected = svc.preview(rule)
        assert len(svc.create(rule)) == expected
        assert len(world.stored_transactions()) == expected


class TestCancel:
    def test_cancel_stops_new_transactions_and_keeps_history(self, world) -> None:
        rule, created = create(world, start_date="2026-03-01")
        cancelled = world.service().cancel(rule.id)
        assert cancelled.cancelled_on == D(2026, 5, 15)
        world.clock.set_today(D(2027, 1, 1))
        assert world.service().generate_due() == []
        assert [t.id for t in world.stored_transactions()] == [t.id for t in created]
        assert world.service().preview(world.stored_rules()[0]) == 0

    def test_cancel_twice_is_rejected(self, world) -> None:
        rule, _ = create(world)
        world.service().cancel(rule.id)
        with pytest.raises(ValidationError):
            world.service().cancel(rule.id)

    def test_cancel_unknown_rule(self, world) -> None:
        with pytest.raises(RuleNotFound):
            world.service().cancel(uuid4())


class TestScheduleHelpers:
    def test_next_occurrence_and_description(self, world) -> None:
        svc = world.service()
        monthly = svc.draft(**RENT, start_date="2028-01-31", end_date="2028-03-31")
        assert next_occurrence(monthly, D(2028, 1, 31)) == D(2028, 2, 29)
        assert next_occurrence(monthly, D(2027, 6, 1)) == D(2028, 1, 31)
        assert next_occurrence(monthly, D(2028, 3, 31)) is None
        assert describe_schedule(monthly) == "Monthly on day 31"
        weekly = svc.draft(**{**RENT, "frequency": "weekly"}, start_date="2026-12-18")
        assert describe_schedule(weekly) == "Weekly on Friday"
        assert next_occurrence(weekly, D(9999, 12, 31)) is None
