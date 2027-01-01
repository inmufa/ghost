"""One look at everything the app shows, and what differs from the look before."""

import time
from dataclasses import dataclass, field

from ghost import files, talk
from ghost.app.access import devices
from ghost.app.context import Context
from ghost.app.view import messages, needs, tasks
from ghost.paths import StatePaths

MILLISECONDS = 1000
# Pushes ask git, so they are looked at less often than the files.
PUSHES_EVERY = 5
WHOLE = ("needs", "devices", "projects")

Event = tuple[str, object]


@dataclass
class Look:
    tasks: dict[str, dict]
    needs: list[dict]
    devices: list[dict]
    projects: list[str]

    def as_json(self) -> dict:
        return {
            "tasks": list(self.tasks.values()),
            "needs": self.needs,
            "devices": self.devices,
            "projects": self.projects,
        }


@dataclass
class Reader:
    """Looks at the files; a talk is read again only after it grew."""

    context: Context
    _last: dict[str, tuple[int, dict | None]] = field(default_factory=dict)
    _pushes: list[dict] = field(default_factory=list)
    _pushes_at: float = 0.0
    _pushes_stamp: list[tuple[str, int]] | None = None

    @property
    def paths(self) -> StatePaths:
        return self.context.paths

    def _last_of(self, slot: str) -> dict | None:
        stamp = talk.stamp(self.paths, slot)
        if slot not in self._last or self._last[slot][0] != stamp or stamp < 0:
            rows = talk.last(self.paths, slot, 1)
            self._last[slot] = (stamp, messages.shown(rows[0]) if rows else None)
        return self._last[slot][1]

    def _waiting_pushes(self) -> list[dict]:
        stamp = files.stamps(self.paths.pushes, "*.json")
        is_old = time.monotonic() - self._pushes_at > PUSHES_EVERY
        if is_old or stamp != self._pushes_stamp:
            self._pushes = needs.pushes_waiting(self.paths)
            self._pushes_at = time.monotonic()
            self._pushes_stamp = stamp
        return self._pushes

    def look(self) -> Look:
        projects = self.context.registry.get()
        cards = tasks.cards(self.paths, projects, self._last_of)
        file = self.context.settings.projects_file
        return Look(
            tasks={card["id"]: card for card in cards},
            needs=needs.newest_first(
                [
                    *needs.quick(self.paths, file, self.context.settings.ACCOUNTS),
                    *self._waiting_pushes(),
                ]
            ),
            devices=[
                {"id": one.id, "name": one.name, "seen": int(one.seen * MILLISECONDS)}
                for one in devices.signed_in(self.paths)
            ],
            projects=sorted(projects),
        )

    def said(self, before: Look, now: Look) -> list[Event]:
        """The new messages of each task."""
        found: list[Event] = []
        for task_id, card in now.tasks.items():
            old = before.tasks.get(task_id)
            last = old and old["last"]
            if card["last"] and card["last"] != last:
                rows = messages.since(
                    self.paths, tasks.slot_of(task_id), last["id"] if last else ""
                )
                found.append(("said", {"task": task_id, "messages": rows}))
        return found


def changes(before: Look, now: Look) -> list[Event]:
    found: list[Event] = [
        ("task", card)
        for task_id, card in now.tasks.items()
        if card != before.tasks.get(task_id)
    ]
    found += [("gone", task_id) for task_id in before.tasks if task_id not in now.tasks]
    found += [
        (name, getattr(now, name))
        for name in WHOLE
        if getattr(now, name) != getattr(before, name)
    ]
    return found
