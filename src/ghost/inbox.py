"""Messages for the live owner session: the worker feeds them in between tool calls."""

import fcntl
import json
from collections.abc import Iterator
from contextlib import contextmanager

from ghost import keys
from ghost.paths import StatePaths


@contextmanager
def _locked(paths: StatePaths) -> Iterator[None]:
    with paths.inbox_lock.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _drain(paths: StatePaths) -> list[dict]:
    entries = []
    for file in sorted(paths.inbox.glob("*.json")):
        entries.append(json.loads(file.read_text()))
        file.unlink()
    return entries


def open_live(paths: StatePaths, key: str, project: str) -> None:
    with _locked(paths):
        paths.live_file.write_text(json.dumps({"key": key, "project": project}))


def _live(paths: StatePaths) -> dict:
    try:
        data = json.loads(paths.live_file.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def offer(paths: StatePaths, entry: dict) -> str:
    """Hand a message to the live session of the same project; returns its run key."""
    with _locked(paths):
        live = _live(paths)
        key = str(live.get("key") or "")
        project = entry.get("project")
        if not key or (project and project != live.get("project")):
            return ""
        target = paths.inbox / f"{keys.new()}.json"
        target.write_text(json.dumps(entry, ensure_ascii=False))
        return key


def put_back(paths: StatePaths, entries: list[dict]) -> None:
    """Messages fed to a session that ended before reading them."""
    with _locked(paths):
        for entry in entries:
            target = paths.inbox / f"{keys.new()}.json"
            target.write_text(json.dumps(entry, ensure_ascii=False))


def take(paths: StatePaths) -> list[dict]:
    with _locked(paths):
        return _drain(paths)


def close_live(paths: StatePaths) -> list[dict]:
    """Stop accepting messages; returns any that arrived but were not fed yet."""
    with _locked(paths):
        paths.live_file.unlink(missing_ok=True)
        return _drain(paths)


def waiting(paths: StatePaths) -> int:
    return len(list(paths.inbox.glob("*.json")))
