"""Shared pytest fixtures for the UI and system tests.

pytest loads every ``conftest.py`` automatically and makes its fixtures
available to all tests in this folder and below, without an import; a test
just names the fixture as a parameter. The helpers the tests import
directly are in ``tests.ui_harness``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.domain.clock import FixedClock
from src.ui import services
from tests.ui_harness import DEFAULT_TODAY, UiHarness


@pytest.fixture
def ui_harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> UiHarness:
    """The app running on a temporary data folder, with today fixed at 2026-05-15.

    ``monkeypatch`` points the app's data folder and clock at the test's own
    temporary folder and a FixedClock, and undoes both after the test, so no
    test touches the real ``data/`` folder or depends on the system date.
    """
    clock: FixedClock = FixedClock(DEFAULT_TODAY)
    monkeypatch.setattr(services, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(services, "get_clock", lambda: clock)
    return UiHarness(tmp_path, clock)
