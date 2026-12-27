"""Step recording for the v1 system tests.

Each test checks its case's steps in order through the ``steps`` fixture.
A failed check is recorded and the test carries on, so one wrong value
doesn't hide the results of the steps after it. ``steps.finish()`` then
fails the test if any step failed.

Set ST_RESULTS to a file path to save every step's actual result as JSON,
for filling in the Actual result column of the test report:

    ST_RESULTS=st-results.json pytest tests/system -v
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

import pytest

RESULTS: Dict[str, List[Dict[str, Any]]] = {}


class Steps:
    def __init__(self, case: str) -> None:
        self.case = case
        self.rows: List[Dict[str, Any]] = []

    def check(self, step: int, actual: Any, expected: Any) -> None:
        """Record ``actual`` for ``step``; it passes if it equals ``expected``."""
        self.rows.append({"step": step, "actual": actual, "expected": expected, "pass": actual == expected})

    def check_that(self, step: int, actual: Any, passed: bool, expected: str) -> None:
        """Record ``actual`` for ``step`` when pass/fail isn't simple equality."""
        self.rows.append({"step": step, "actual": actual, "expected": expected, "pass": bool(passed)})

    def finish(self) -> None:
        failed = [r for r in self.rows if not r["pass"]]
        assert not failed, "\n".join(
            f"{self.case} step {r['step']}: expected {r['expected']!r}, got {r['actual']!r}" for r in failed
        )


@pytest.fixture
def steps(request) -> Steps:
    number = request.node.name.split("_")[1][2:]  # "test_st07_..." -> "07"
    recorder = Steps(f"ST-{number}")
    RESULTS[recorder.case] = recorder.rows
    return recorder


def pytest_sessionfinish(session) -> None:
    path = os.environ.get("ST_RESULTS")
    if path and RESULTS:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(RESULTS.items())), f, indent=2, default=str)
