import json
import shutil
from dataclasses import dataclass

from ghost.paths import StatePaths
from ghost.pending import is_valid_key


@dataclass(frozen=True)
class Plan:
    key: str
    project: str
    text: str
    items: list


def save(paths: StatePaths, key: str, project: str, text: str, items: list) -> None:
    body = json.dumps({"project": project, "text": text, "items": items})
    (paths.plans / f"{key}.json").write_text(body)


def _read(paths: StatePaths, key: str) -> Plan | None:
    file = paths.plans / f"{key}.json"
    if not is_valid_key(key) or not file.exists():
        return None
    raw = json.loads(file.read_text())
    return Plan(key, raw["project"], raw["text"], raw["items"])


def unannounced(paths: StatePaths) -> list[Plan]:
    keys = [file.stem for file in sorted(paths.plans.glob("*.json"))]
    fresh = [key for key in keys if not (paths.announced / f"plan-{key}").exists()]
    return [plan for key in fresh if (plan := _read(paths, key))]


def mark_announced(paths: StatePaths, key: str) -> None:
    (paths.announced / f"plan-{key}").touch()


def take(paths: StatePaths, key: str, *, approved: bool) -> Plan | None:
    plan = _read(paths, key)
    if plan is None:
        return None
    target = paths.plans_used / f"{key}.{'approved' if approved else 'skipped'}.json"
    shutil.move(paths.plans / f"{key}.json", target)
    return plan
