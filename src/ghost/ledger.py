import hashlib
import json
import time
from dataclasses import dataclass

from ghost.paths import StatePaths
from ghost.projects import KEY_PATTERN

DAY = 24 * 60 * 60
SUMMARY_CHARS = 90


@dataclass(frozen=True)
class Task:
    key: str
    project: str
    kind: str
    status: str
    summary: str
    fingerprint: str
    created: float
    payload: dict


def fingerprint(project: str | None, payload: dict) -> str:
    texts = [item.get("text", "") for item in payload.get("items", [])]
    body = "|".join([project or "", payload.get("text", ""), *texts])
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def _summary(payload: dict) -> str:
    items = payload.get("items") or []
    text = payload.get("text") or (items[0].get("text", "") if items else "")
    return text.replace("\n", " ")[:SUMMARY_CHARS]


def create(paths: StatePaths, key: str, project: str | None, payload: dict) -> None:
    entry = {
        "project": project or "general",
        "kind": payload.get("kind") or "owner",
        "status": "queued",
        "summary": _summary(payload),
        "fingerprint": fingerprint(project, payload),
        "created": time.time(),
        "payload": payload,
    }
    (paths.tasks / f"{key}.json").write_text(json.dumps(entry, ensure_ascii=False))


def _load(paths: StatePaths, key: str) -> Task | None:
    file = paths.tasks / f"{key}.json"
    if not KEY_PATTERN.match(key) or not file.exists():
        return None
    return Task(key=key, **json.loads(file.read_text()))


def get(paths: StatePaths, key: str) -> Task | None:
    return _load(paths, key)


def set_status(paths: StatePaths, key: str, status: str) -> None:
    file = paths.tasks / f"{key}.json"
    if file.exists():
        raw = json.loads(file.read_text())
        file.write_text(json.dumps({**raw, "status": status}, ensure_ascii=False))


def recent(paths: StatePaths, count: int) -> list[Task]:
    keys = [file.stem for file in sorted(paths.tasks.glob("*.json"))][-count:]
    return [task for key in keys if (task := _load(paths, key))]


def is_duplicate(paths: StatePaths, project: str, payload: dict) -> bool:
    mark = fingerprint(project, payload)
    since = time.time() - DAY
    return any(
        task.fingerprint == mark
        and task.created >= since
        and task.status != "cancelled"
        for task in recent(paths, 200)
    )
