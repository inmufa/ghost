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


def unannounced(folder: Path) -> list[dict]:
    found = [json.loads(f.read_text()) for f in sorted(folder.glob("*.json"))]
    return [item for item in found if not item["announced"]]


def mark_announced(folder: Path, item: dict) -> None:
    files.write_json(folder / f"{item['task']}.json", {**item, "announced": True})


def drop(folder: Path, task: str) -> None:
    (folder / f"{task}.json").unlink(missing_ok=True)


def take(folder: Path, task: str, key: str = "") -> dict | None:
    """The payload of the open offer, which is then gone."""
    try:
        item = json.loads((folder / f"{task}.json").read_text())
    except (OSError, ValueError):
        return None
    if key and item["key"] != key:
        return None
    drop(folder, task)
    return item["payload"]
