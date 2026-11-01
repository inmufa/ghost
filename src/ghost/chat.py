"""Per-project conversation threads: owner runs resume the same Claude session."""

import json

from ghost.paths import StatePaths

MAX_RUNS = (
    6  # a thread this long is dropped: every resumed turn re-reads the whole thread
)


def _load(paths: StatePaths) -> dict:
    try:
        data = json.loads(paths.chat_file.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(paths: StatePaths, data: dict) -> None:
    paths.chat_file.write_text(json.dumps(data))


def session(paths: StatePaths, project: str) -> str:
    entry = _load(paths).get(project) or {}
    if int(entry.get("runs", 0)) >= MAX_RUNS:
        return ""
    return str(entry.get("session", ""))


def remember(paths: StatePaths, project: str, session_id: str) -> None:
    if not session_id:
        return
    data = _load(paths)
    runs = int((data.get(project) or {}).get("runs", 0)) + 1
    data[project] = {"session": session_id, "runs": runs}
    _save(paths, data)


def drop(paths: StatePaths, project: str) -> int:
    """Forget a project's thread; returns how many runs it had."""
    data = _load(paths)
    entry = data.pop(project, None)
    _save(paths, data)
    return int((entry or {}).get("runs", 0))


def drop_all(paths: StatePaths) -> int:
    data = _load(paths)
    _save(paths, {})
    return sum(int(e.get("runs", 0)) for e in data.values() if isinstance(e, dict))


def threads(paths: StatePaths) -> dict[str, int]:
    """Projects with a live thread and how many runs each has."""
    return {
        name: int(e.get("runs", 0))
        for name, e in _load(paths).items()
        if isinstance(e, dict) and e.get("session")
    }


def summary(paths: StatePaths, project: str) -> str:
    return str((_load(paths).get(project) or {}).get("summary", ""))


def compacted(paths: StatePaths, project: str, text: str) -> None:
    """Replace the thread by a summary that seeds the next fresh session."""
    data = _load(paths)
    data[project] = {"session": "", "runs": 0, "summary": text}
    _save(paths, data)
