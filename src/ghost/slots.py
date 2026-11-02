"""Sessions: one per project, each with its own worker lock, inbox and stack."""

import json
from pathlib import Path

from ghost import runner
from ghost.paths import StatePaths

GENERAL = "general"
TEAM_SUFFIX = ".team"
MAP_LIMIT = 2000


def name_of(project: str | None, kind: str = "owner") -> str:
    base = project or GENERAL
    return base + TEAM_SUFFIX if kind == "team_batch" else base


def project_of(slot: str) -> str | None:
    base = slot.removesuffix(TEAM_SUFFIX)
    return None if base == GENERAL else base


def of_run(run_file: Path) -> str:
    try:
        payload = json.loads(run_file.read_text())
    except (OSError, ValueError):
        return GENERAL
    return name_of(payload.get("project"), payload.get("kind") or "owner")


def names(paths: StatePaths) -> list[str]:
    return sorted(d.name for d in paths.slots.glob("*") if d.is_dir())


def scoped(paths: StatePaths, slot: str) -> StatePaths:
    sp = paths.at(slot)
    for folder in (sp.slots / slot, sp.inbox, sp.stacked):
        folder.mkdir(parents=True, exist_ok=True)
    return sp


def running(paths: StatePaths) -> dict[str, dict]:
    """Active run per session, only while a live worker holds that session's lock."""
    found = {}
    for slot in names(paths):
        sp = paths.at(slot)
        if not runner.is_busy(sp):
            continue
        try:
            found[slot] = json.loads(sp.active_file.read_text())
        except (OSError, ValueError):
            continue
    return found


def current(paths: StatePaths) -> str:
    file = paths.root / "current_slot"
    return file.read_text().strip() if file.exists() else ""


def choose(paths: StatePaths, slot: str) -> None:
    (paths.root / "current_slot").write_text(slot)


def _map(paths: StatePaths) -> dict:
    try:
        return json.loads((paths.root / "msg_slots.json").read_text())
    except (OSError, ValueError):
        return {}


def link(paths: StatePaths, message_id: int | None, slot: str) -> None:
    """Remember which session a chat message belongs to, for reply routing."""
    if not message_id:
        return
    data = _map(paths)
    data[str(message_id)] = slot
    kept = dict(list(data.items())[-MAP_LIMIT:])
    (paths.root / "msg_slots.json").write_text(json.dumps(kept))


def of_message(paths: StatePaths, message_id: int | None) -> str:
    return _map(paths).get(str(message_id), "") if message_id else ""
