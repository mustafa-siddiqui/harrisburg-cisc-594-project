"""Privacy settings for the Streamlit server (risk R12)."""

from __future__ import annotations

import tomllib
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml"


def load() -> dict:
    with CONFIG.open("rb") as f:
        return tomllib.load(f)


def test_server_only_listens_on_this_computer() -> None:
    assert load()["server"]["address"] == "localhost"


def test_usage_statistics_are_off() -> None:
    assert load()["browser"]["gatherUsageStats"] is False
