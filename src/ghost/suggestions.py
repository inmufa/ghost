"""Work the main chat proposes: it starts when the owner says so."""

import json
from pathlib import Path

from ghost import keys
from ghost.paths import StatePaths

KEY_LENGTH = 8  # a Telegram button carries 64 bytes, the task name included
NOTE = "Brief that the main chat proposed for this task, not started yet:"


def _file(paths: StatePaths, task: str) -> Path:
    return paths.suggested / f"{task}.json"


def put(paths: StatePaths, task: str, payload: dict) -> None:
    """A task has one open suggestion; a new one replaces it."""
    key = keys.new()[-KEY_LENGTH:]
    body = {"key": key, "task": task, "payload": payload, "announced": False}
    _file(paths, task).write_text(json.dumps(body, ensure_ascii=False))


def unannounced(paths: StatePaths) -> list[dict]:
    found = [json.loads(f.read_text()) for f in sorted(paths.suggested.glob("*.json"))]
    return [item for item in found if not item["announced"]]


def mark_announced(paths: StatePaths, item: dict) -> None:
    body = json.dumps({**item, "announced": True}, ensure_ascii=False)
    _file(paths, item["task"]).write_text(body)


def take(paths: StatePaths, task: str, key: str = "") -> dict | None:
    """The payload of the open suggestion, which is then gone."""
    file = _file(paths, task)
    try:
        item = json.loads(file.read_text())
    except (OSError, ValueError):
        return None
    if key and item["key"] != key:
        return None
    file.unlink()
    return item["payload"]


def absorb(paths: StatePaths, task: str, text: str) -> str:
    """The owner answered in the topic instead: their words come with the brief."""
    payload = take(paths, task)
    return f"{NOTE}\n{payload['text']}\n\nThe owner says:\n{text}" if payload else text
