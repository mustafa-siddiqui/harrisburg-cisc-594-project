"""Project-wide rules checked by scanning the source tree."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

# Reading the system date anywhere but SystemClock makes behavior depend on
# the day the code runs (risk R4). Tests are exempt.
_TODAY_PATTERN = re.compile(r"\b(date\.today|datetime\.now|datetime\.utcnow|datetime\.today|time\.time)\s*\(")
_ALLOWED = {SRC / "domain" / "clock.py"}


def test_only_system_clock_reads_the_system_date() -> None:
    offenders = []
    for path in SRC.rglob("*.py"):
        if path in _ALLOWED or path.name.startswith("test_"):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _TODAY_PATTERN.search(line):
                offenders.append(f"{path.relative_to(SRC.parent)}:{number}: {line.strip()}")
    assert not offenders, "Use an injected Clock instead:\n" + "\n".join(offenders)
