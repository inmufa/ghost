"""Work that waits for the owner's tap: one open offer per task, one file each."""

import json
from pathlib import Path

from ghost import files, keys

KEY_LENGTH = 8  # a Telegram button carries 64 bytes, the task name included


def put(folder: Path, task: str, payload: dict) -> None:
    """A task has one open offer; a new one replaces it."""
    key = keys.new()[-KEY_LENGTH:]
    body = {"key": key, "task": task, "payload": payload, "announced": False}
    files.write_json(folder / f"{task}.json", body)


def _read(file: Path) -> dict | None:
    try:
        return json.loads(file.read_text())
    except (OSError, ValueError):
        return None


def waiting(folder: Path) -> list[dict]:
    """All open offers; one taken at this very moment is left out."""
    return [item for f in sorted(folder.glob("*.json")) if (item := _read(f))]


def unannounced(folder: Path) -> list[dict]:
    return [item for item in waiting(folder) if not item["announced"]]


def mark_announced(folder: Path, item: dict) -> None:
    files.write_json(folder / f"{item['task']}.json", {**item, "announced": True})


def drop(folder: Path, task: str) -> None:
    (folder / f"{task}.json").unlink(missing_ok=True)


def take(folder: Path, task: str, key: str = "") -> dict | None:
    """The payload of the open offer, which is then gone."""
    item = _read(folder / f"{task}.json")
    if item is None:
        return None
    if key and item["key"] != key:
        return None
    drop(folder, task)
    return item["payload"]
