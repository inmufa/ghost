"""Per-project conversation threads.

A thread is resumed only while its prompt cache is still warm and it is not too big;
otherwise the next run starts fresh from a short local digest of recent exchanges.
The same digest carries a thread over to another Claude account.
"""

import json
import time

from ghost import filelock
from ghost.paths import StatePaths

WARM_SECONDS = 55 * 60
MAX_RESUME_TOKENS = 90_000
KEEP_EXCHANGES = 6
ASK_CHARS = 700
ANSWER_CHARS = 1500
RECENT = "_recent"


def _load(paths: StatePaths) -> dict:
    try:
        data = json.loads(paths.chat_file.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(paths: StatePaths, data: dict) -> None:
    paths.chat_file.write_text(json.dumps(data, ensure_ascii=False))


def _entry(paths: StatePaths, project: str) -> dict:
    entry = _load(paths).get(project)
    return entry if isinstance(entry, dict) else {}


def session(paths: StatePaths, project: str, account: str, now: float = 0.0) -> str:
    """The thread to resume, or empty when a fresh session is cheaper."""
    entry = _entry(paths, project)
    age = (now or time.time()) - float(entry.get("last_at") or 0)
    if entry.get("account", account) != account or age > WARM_SECONDS:
        return ""
    if int(entry.get("tokens") or 0) > MAX_RESUME_TOKENS:
        return ""
    return str(entry.get("session") or "")


def remember(  # noqa: PLR0913
    paths: StatePaths,
    project: str,
    *,
    session_id: str,
    account: str,
    tokens: int,
    ask: str,
    answer: str,
) -> None:
    with filelock.held(paths.chat_file):
        data = _load(paths)
        entry = data.get(project) if isinstance(data.get(project), dict) else {}
        history = [
            *entry.get("history", []),
            {"ask": ask[:ASK_CHARS], "answer": answer},
        ]
        for item in history:
            item["answer"] = item["answer"][:ANSWER_CHARS]
        recent = data.get(RECENT) if isinstance(data.get(RECENT), list) else []
        data[RECENT] = [*recent, {"project": project, **history[-1]}][-KEEP_EXCHANGES:]
        data[project] = {
            **entry,
            "session": session_id,
            "account": account,
            "tokens": tokens,
            "last_at": time.time(),
            "history": history[-KEEP_EXCHANGES:],
        }
        _save(paths, data)


def seed(paths: StatePaths, project: str) -> str:
    """Summary plus the last exchanges, for a fresh session that continues the thread."""
    data = _load(paths)
    entry = _entry(paths, project)
    own = entry.get("history", [])
    others = [
        item
        for item in data.get(RECENT, [])
        if isinstance(item, dict) and item.get("project") != project
    ]
    parts = [str(entry.get("summary") or "")]
    parts.extend(
        f"[{item.get('project', project)}] Owner: {item.get('ask', '')}\n"
        f"Ghost: {item.get('answer', '')}"
        for item in [*others, *own]
    )
    return "\n\n".join(part for part in parts if part)


def drop(paths: StatePaths, project: str) -> int:
    """Forget a project's thread; returns how many exchanges it had."""
    with filelock.held(paths.chat_file):
        data = _load(paths)
        entry = data.pop(project, None)
        _save(paths, data)
        return len((entry or {}).get("history", []))


def drop_all(paths: StatePaths) -> int:
    with filelock.held(paths.chat_file):
        data = _load(paths)
        _save(paths, {})
        data.pop(RECENT, None)
        return sum(
            len(e.get("history", [])) for e in data.values() if isinstance(e, dict)
        )


def threads(paths: StatePaths) -> dict[str, int]:
    """Projects with a thread and how many exchanges each holds."""
    return {
        name: len(e.get("history", []))
        for name, e in _load(paths).items()
        if isinstance(e, dict) and (e.get("session") or e.get("history"))
    }


def compacted(paths: StatePaths, project: str, text: str) -> None:
    """Replace the thread by a summary that seeds the next fresh session."""
    with filelock.held(paths.chat_file):
        data = _load(paths)
        data[project] = {"summary": text, "history": []}
        _save(paths, data)
