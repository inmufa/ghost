"""Which Claude session belongs to a task, plus a short log of recent exchanges.

A task keeps the same session for good: every request resumes it. The log is only used
when that session cannot be resumed, such as after a switch to another Claude account
or after /new, so the next session does not start blind.
"""

import json
import time
import uuid

from ghost import filelock
from ghost.paths import StatePaths

KEEP_EXCHANGES = 6
ASK_CHARS = 700
ANSWER_CHARS = 1500
STICKY_LEVELS = ("normal", "hard")


def _load(paths: StatePaths) -> dict:
    try:
        data = json.loads(paths.chat_file.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(paths: StatePaths, data: dict) -> None:
    staging = paths.chat_file.with_suffix(".tmp")
    staging.write_text(json.dumps(data, ensure_ascii=False))
    staging.replace(paths.chat_file)


def entry(paths: StatePaths, task: str) -> dict:
    found = _load(paths).get(task)
    return found if isinstance(found, dict) else {}


def session(paths: StatePaths, task: str, account: str) -> str:
    """The task's session on this account, or empty when it has none yet."""
    return str((entry(paths, task).get("sessions") or {}).get(account) or "")


def bind(paths: StatePaths, task: str, account: str, session_id: str) -> None:
    with filelock.held(paths.chat_file):
        data = _load(paths)
        item = data.setdefault(task, {})
        item.setdefault("sessions", {})[account] = session_id
        _save(paths, data)


def new_id() -> str:
    return str(uuid.uuid4())


def begin(paths: StatePaths, task: str, account: str) -> str:
    """Give the task a new session id, saved before the first run starts."""
    session_id = new_id()
    bind(paths, task, account, session_id)
    return session_id


def remember(
    paths: StatePaths, task: str, *, tokens: int, ask: str, answer: str, level: str = ""
) -> None:
    with filelock.held(paths.chat_file):
        data = _load(paths)
        item = data.setdefault(task, {})
        row = {"ask": ask[:ASK_CHARS], "answer": answer[:ANSWER_CHARS]}
        item["history"] = [*item.get("history", []), row][-KEEP_EXCHANGES:]
        item["tokens"] = tokens
        if level in STICKY_LEVELS:
            item["level"] = level
        item["last_at"] = time.time()
        _save(paths, data)


def seed(paths: StatePaths, task: str) -> str:
    """The last exchanges, for a new session that takes over the task."""
    return "\n\n".join(
        f"Owner: {row.get('ask', '')}\nGhost: {row.get('answer', '')}"
        for row in entry(paths, task).get("history", [])
    )


def drop(paths: StatePaths, task: str) -> int:
    """Forget a task's session and log; returns how many exchanges it had."""
    with filelock.held(paths.chat_file):
        data = _load(paths)
        item = data.pop(task, None) or {}
        _save(paths, data)
        return len(item.get("history", []))


def threads(paths: StatePaths) -> dict[str, dict]:
    """Tasks that have a session."""
    return {
        name: item
        for name, item in _load(paths).items()
        if isinstance(item, dict) and item.get("sessions")
    }


def session_ids(paths: StatePaths) -> set[str]:
    return {
        sid for item in threads(paths).values() for sid in item["sessions"].values()
    }
