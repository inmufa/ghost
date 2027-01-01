"""The owner's messages on their way into a task, from the bot and from the app."""

from pathlib import Path
from typing import NamedTuple

from ghost import control, runner, suggestions
from ghost.paths import StatePaths


class Started(NamedTuple):
    run_file: Path
    entries: list[dict]
    project: str | None


def busy(paths: StatePaths) -> bool:
    queued = bool(control.queued_runs(paths))
    return queued or control.owner_busy(paths) or runner.is_busy(paths)


def start_stack(paths: StatePaths) -> Started | None:
    """Run every stacked message of the task as one combined command."""
    entries = control.take_stack(paths)
    if not entries:
        return None
    project = next((e["project"] for e in reversed(entries) if e.get("project")), None)
    text = control.combine([e["text"] for e in entries])
    payload = {
        "source": "bot",
        "kind": "owner",
        "text": suggestions.absorb(paths, project or "", text),
        "reply_to": entries[-1].get("reply_to"),
    }
    if any(e.get("allow_push") for e in entries):
        payload["allow_push"] = True
    return Started(runner.launch(paths, payload, project), entries, project)
