"""Stopping one session or all of them."""

from ghost import control, slots
from ghost.paths import StatePaths


def targets(paths: StatePaths, project: str) -> list[StatePaths]:
    """One session when a project is named, else every session."""
    if project:
        return [slots.scoped(paths, slots.name_of(project))]
    return [paths.at(slot) for slot in slots.names(paths)]


def stop(paths: StatePaths, project: str = "") -> control.StopResult:
    killed, cancelled = False, 0
    scopes = targets(paths, project)
    if not project:
        scopes.insert(0, paths)
    for sp in scopes:
        result = control.stop(sp)
        killed = killed or result.killed
        cancelled += result.cancelled
    return control.StopResult(killed=killed, cancelled=cancelled)
