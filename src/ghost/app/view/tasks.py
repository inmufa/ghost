"""The tasks as the app shows them: who works, on what step, and the last words."""

import json
from collections.abc import Callable
from pathlib import Path

from ghost import control, models, saved, slots
from ghost.bot.progress import activity_of
from ghost.paths import StatePaths
from ghost.projects import Project

GHOST = "ghost"
GHOST_NAME, ALL_PROJECTS = "Ghost", "All projects"
# A task that is really called ghost keeps its name apart from the main chat.
GHOST_TASK = "ghost.task"
STARTING, PAUSED = "Starting", "Paused, waiting for you to resume"
MILLISECONDS = 1000

LastOf = Callable[[str], dict | None]


def id_of(slot: str) -> str:
    base = slot.removesuffix(saved.TEAM_SUFFIX) or saved.GENERAL
    return {saved.GENERAL: GHOST, GHOST: GHOST_TASK}.get(base, base)


def slot_of(task_id: str) -> str:
    return {GHOST: saved.GENERAL, GHOST_TASK: GHOST}.get(task_id, task_id)


def exists(paths: StatePaths, slot: str) -> bool:
    item = saved.get(paths, slot)
    return slot == saved.GENERAL or (
        item is not None and item.slug == slot and not item.archived
    )


def _run(paths: StatePaths, slot: str, running: dict[str, dict]) -> dict:
    """What the task does now; a run that waits for its turn counts as work."""
    for name in (slot, slot + saved.TEAM_SUFFIX):
        if name in running:
            step = activity_of(paths, str(running[name].get("key", "")))
            return {
                "isWorking": True,
                "step": step[:1].upper() + step[1:],
                "startedAt": _since(paths.at(name).active_file),
            }
    sp = paths.at(slot)
    waiting = control.queued_runs(sp) + control.stacked(sp)
    if not waiting:
        return {"isWorking": False, "step": "", "startedAt": 0}
    step = PAUSED if control.is_paused(paths) else STARTING
    return {"isWorking": True, "step": step, "startedAt": _since(waiting[0])}


def _since(file: Path) -> int:
    try:
        return int(file.stat().st_mtime * MILLISECONDS)
    except OSError:
        return 0


def _model(paths: StatePaths, slot: str) -> str:
    """The owner's choice, else the model of the last run."""
    if name := models.of_task(paths, slot) or models.chosen(paths):
        return name
    try:
        last = str(json.loads(paths.at(slot).ctx_file.read_text()).get("model"))
    except (OSError, ValueError, AttributeError):
        last = ""
    usual = "opus" if slot == saved.GENERAL else "sonnet"
    return next((name for name in models.CHOICES if name in last), usual)


def _folder(item: saved.Saved, projects: dict[str, Project]) -> str:
    names = [name for name, one in projects.items() if one.repo == item.repo]
    return names[0] if names else Path(item.repo).name


def _card(
    paths: StatePaths,
    slot: str,
    names: tuple[str, str],
    running: dict[str, dict],
    last: dict | None,
) -> dict:
    return {
        "id": id_of(slot),
        "name": names[0],
        "folder": names[1],
        **_run(paths, slot, running),
        "model": _model(paths, slot),
        "last": last,
    }


def cards(
    paths: StatePaths, projects: dict[str, Project], last_of: LastOf
) -> list[dict]:
    running = slots.running(paths)
    names = {saved.GENERAL: (GHOST_NAME, ALL_PROJECTS)}
    for item in saved.load(paths).values():
        if not item.archived and item.slug != saved.GENERAL:
            names[item.slug] = (item.title, _folder(item, projects))
    return [
        _card(paths, slot, name, running, last_of(slot)) for slot, name in names.items()
    ]
