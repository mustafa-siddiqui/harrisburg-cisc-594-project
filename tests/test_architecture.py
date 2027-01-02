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


def test_no_form_clears_on_submit() -> None:
    """DEF-2: ``clear_on_submit`` also clears a form after a validation error.

    Forms reset explicitly after a successful save instead (``reset_form``).
    Streamlit's AppTest does not simulate ``clear_on_submit``, so the UI tests
    cannot catch it coming back; this scan does.
    """
    offenders = [
        f"{path.relative_to(SRC.parent)}:{number}: {line.strip()}"
        for path in (SRC / "ui").rglob("*.py")
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"clear_on_submit\s*=", line)
    ]
    assert not offenders, "Use reset_form() after a successful save instead:\n" + "\n".join(offenders)
