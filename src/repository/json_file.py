"""Reading and writing the versioned JSON files used by the v1 repositories.

Every data file has the same envelope as the v0 transactions file:

    {"schema_version": <int>, "<items_key>": [ ... ]}

Writes go to a temporary file that then replaces the real one, so a failed
write never leaves a half-written file behind.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Iterable, List, Optional

from src.domain.exceptions import PersistenceError, UnsupportedSchemaVersion


def read_items(path: Path, items_key: str, supported_versions: Iterable[int]) -> Optional[List[Any]]:
    """Return the item list from ``path``, or None if the file does not exist.

    Raises:
        PersistenceError: unreadable file, malformed JSON, or wrong shape.
        UnsupportedSchemaVersion: missing or unknown schema_version.
    """
    supported = tuple(supported_versions)
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        raise PersistenceError(message=f"Failed to read {path}: {e}") from e
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise PersistenceError(message=f"Malformed JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise PersistenceError(message=f"Top-level JSON value in {path} must be an object")

    version = data.get("schema_version")
    if isinstance(version, bool) or version not in supported:
        raise UnsupportedSchemaVersion(
            found_version=version if isinstance(version, int) and not isinstance(version, bool) else -1,
            expected_version=max(supported),
        )

    items = data.get(items_key)
    if not isinstance(items, list):
        raise PersistenceError(message=f"'{items_key}' in {path} must be a list")
    return items


def write_items(path: Path, schema_version: int, items_key: str, items: List[Any]) -> None:
    """Atomically write ``items`` to ``path`` under the standard envelope."""
    payload = {"schema_version": schema_version, items_key: items}
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp_path, path)
    except OSError as e:
        raise PersistenceError(message=f"Failed to write {path}: {e}") from e
