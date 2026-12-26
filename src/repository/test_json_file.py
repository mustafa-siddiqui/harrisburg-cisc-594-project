"""Unit tests for the shared versioned-JSON helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.domain.exceptions import PersistenceError, UnsupportedSchemaVersion
from src.repository.json_file import read_items, write_items


def test_missing_file_returns_none(tmp_path: Path) -> None:
    assert read_items(tmp_path / "nope.json", "things", (1,)) is None


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "things.json"
    write_items(path, 3, "things", [{"a": 1}])
    assert json.loads(path.read_text()) == {"schema_version": 3, "things": [{"a": 1}]}
    assert read_items(path, "things", (3,)) == [{"a": 1}]
    assert not path.with_suffix(".json.tmp").exists()


@pytest.mark.parametrize(
    "content",
    ["{broken", "[1, 2]", '{"schema_version": 1, "things": {}}', '{"schema_version": 1}'],
    ids=["malformed", "not-object", "items-not-list", "items-missing"],
)
def test_bad_shapes_raise_persistence_error(tmp_path: Path, content: str) -> None:
    path = tmp_path / "things.json"
    path.write_text(content)
    with pytest.raises(PersistenceError):
        read_items(path, "things", (1,))


@pytest.mark.parametrize("version", [None, 0, 2, "1", True])
def test_unsupported_versions(tmp_path: Path, version) -> None:
    path = tmp_path / "things.json"
    path.write_text(json.dumps({"schema_version": version, "things": []}))
    with pytest.raises(UnsupportedSchemaVersion) as exc:
        read_items(path, "things", (1,))
    assert exc.value.expected_version == 1


def test_unreadable_file_raises_persistence_error(tmp_path: Path) -> None:
    folder = tmp_path / "is_a_directory.json"
    folder.mkdir()
    with pytest.raises(PersistenceError):
        read_items(folder, "things", (1,))


def test_failed_write_keeps_previous_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "things.json"
    write_items(path, 1, "things", ["old"])

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("src.repository.json_file.os.replace", boom)
    with pytest.raises(PersistenceError):
        write_items(path, 1, "things", ["new"])
    assert read_items(path, "things", (1,)) == ["old"]
