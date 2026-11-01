"""Read-only Telegram access for workers, served by the watcher.

Workers never open the Telethon session (one process owns it). They drop a JSON
request into the state dir and wait for the watcher's reply file.
"""

import contextlib
import json
import time
import uuid
from pathlib import Path

from ghost.paths import StatePaths

OPS = frozenset({"chats", "history", "search"})
DEFAULT_LIMIT = 30
MAX_LIMIT = 200
TIMEOUT_SECONDS = 60
POLL_SECONDS = 0.5


def _write(target: Path, payload: dict) -> None:
    staging = target.with_suffix(".tmp")
    staging.write_text(json.dumps(payload, ensure_ascii=False))
    staging.rename(target)


def clamp(limit: int) -> int:
    return max(1, min(limit, MAX_LIMIT))


def request(
    paths: StatePaths, op: str, timeout: float = TIMEOUT_SECONDS, **args
) -> dict:
    if op not in OPS:
        return {"error": f"unknown op {op}"}
    paths.tg_requests.mkdir(parents=True, exist_ok=True)
    paths.tg_replies.mkdir(parents=True, exist_ok=True)
    key = f"{time.time_ns()}-{uuid.uuid4().hex[:6]}"
    _write(paths.tg_requests / f"{key}.json", {"op": op, **args})
    reply = paths.tg_replies / f"{key}.json"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if reply.exists():
            data = json.loads(reply.read_text())
            reply.unlink()
            return data
        time.sleep(POLL_SECONDS)
    (paths.tg_requests / f"{key}.json").unlink(missing_ok=True)
    return {"error": "watcher did not answer (is ghost-watcher running?)"}


def take(paths: StatePaths) -> list[tuple[str, dict]]:
    taken = []
    for file in sorted(paths.tg_requests.glob("*.json")):
        with contextlib.suppress(OSError, ValueError):
            taken.append((file.stem, json.loads(file.read_text())))
        file.unlink(missing_ok=True)
    return taken


def reply(paths: StatePaths, key: str, payload: dict) -> None:
    _write(paths.tg_replies / f"{key}.json", payload)
