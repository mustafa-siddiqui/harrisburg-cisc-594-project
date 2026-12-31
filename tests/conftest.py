"""The ``ui`` fixture shared by the UI and system tests (helpers are in ``tests.ui_harness``)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.domain.clock import FixedClock
from src.ui import services
from tests.ui_harness import DEFAULT_TODAY, UiHarness


@pytest.fixture
def ui(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> UiHarness:
    clock: FixedClock = FixedClock(DEFAULT_TODAY)
    monkeypatch.setattr(services, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(services, "get_clock", lambda: clock)
    return UiHarness(tmp_path, clock)
