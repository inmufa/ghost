"""Everything that waits for the owner.

The id of a need holds a fingerprint of what it shows. When the thing changes, the id
changes too, so a tap can only ever settle what the owner really saw.
"""

import hashlib
import json
from pathlib import Path

from ghost import gitinfo, mirror, offers, pending, pushes, questions, saved
from ghost.app.access import devices
from ghost.app.view.tasks import GHOST, id_of
from ghost.paths import StatePaths
from ghost.projects import chat_names

MILLISECONDS = 1000
MAX_CHANGES = 20
TITLE = 160


def _id(kind: str, key: str, *seen: str) -> str:
    mark = hashlib.sha256("\0".join(seen).encode()).hexdigest()[:12]
    return f"{kind}:{key}:{mark}"


def key_of(need: dict) -> str:
    return need["id"].split(":", 2)[1]


def _at(file: Path) -> int:
    try:
        return int(file.stat().st_mtime * MILLISECONDS)
    except OSError:
        return 0


def _headline(text: str) -> tuple[str, str]:
    """(short title, the whole text when the title could not hold it)."""
    line = text.strip().split("\n", 1)[0]
    if line == text.strip() and len(line) <= TITLE:
        return line, ""
    return (line if len(line) <= TITLE else line[: TITLE - 1] + "…"), text.strip()


def _with_details(need: dict, details: str) -> dict:
    return {**need, "details": details} if details else need


def _questions(paths: StatePaths) -> list[dict]:
    return [
        {
            "id": _id("question", one.key, one.text, *one.options),
            "kind": "question",
            "task": id_of(one.project),
            "at": _at(paths.questions / f"{one.key}.json"),
            "title": one.text,
            "options": one.options,
        }
        for one in questions.waiting(paths)
    ]


def _suggestions(paths: StatePaths) -> list[dict]:
    found = []
    for item in offers.waiting(paths.suggested):
        title, details = _headline(str(item["payload"].get("text", "")))
        need = {
            "id": _id("suggestion", item["task"], item["key"]),
            "kind": "suggestion",
            "task": id_of(item["task"]),
            "at": _at(paths.suggested / f"{item['task']}.json"),
            "title": title,
        }
        found.append(_with_details(need, details))
    return found


def _refused(paths: StatePaths) -> list[dict]:
    found = []
    for item in offers.waiting(paths.refused):
        steps = [mirror.redact(step["text"]) for step in item["payload"]["steps"]]
        several = len(steps) > 1
        need = {
            "id": _id("allow", item["task"], item["key"]),
            "kind": "allow",
            "task": id_of(item["task"]),
            "at": _at(paths.refused / f"{item['task']}.json"),
            "title": f"Do these {len(steps)} steps?" if several else "Do this step?",
        }
        found.append(_with_details(need, "\n\n".join(steps)))
    return found


def pushes_waiting(paths: StatePaths) -> list[dict]:
    found = []
    for file in sorted(paths.pushes.glob("*.json")):
        branches = pushes.waiting(paths, file.stem)
        if not branches:
            continue
        changes = [
            subject
            for one in branches
            for subject in gitinfo.subjects(one["repo"], MAX_CHANGES)
        ]
        count = f"{len(changes)} change{'' if len(changes) == 1 else 's'}"
        found.append(
            {
                "id": _id("push", file.stem, json.dumps(branches)),
                "kind": "push",
                "task": id_of(file.stem),
                "at": _at(file),
                "title": f"Push {count} to {gitinfo.host(branches[0]['repo'])}",
                "changes": changes,
            }
        )
    return found


def _drafts(paths: StatePaths, projects_file: Path) -> list[dict]:
    names = chat_names(projects_file)
    found = []
    for draft in pending.drafts(paths):
        chat = pending.chat_of(draft.key)
        name, project = names.get(chat or 0, ("", ""))
        to = name or ("a chat I have no name for" if chat else "the team")
        found.append(
            {
                "id": _id("draft", draft.key, draft.text),
                "kind": "draft",
                "task": id_of(project or saved.GENERAL),
                "at": _at(paths.pending / f"{draft.key}.txt"),
                "title": f"A message to {to}",
                "to": to,
                "text": draft.text,
            }
        )
    return found


def _knocks(paths: StatePaths) -> list[dict]:
    return [
        {
            "id": _id("device", one.id),
            "kind": "device",
            "task": GHOST,
            "at": int(one.at * MILLISECONDS),
            "title": f"{one.name} wants to sign in",
            "code": one.code,
        }
        for one in devices.waiting(paths)
    ]


def quick(paths: StatePaths, projects_file: Path) -> list[dict]:
    """All but the pushes, which have to ask git."""
    return [
        *_knocks(paths),
        *_questions(paths),
        *_suggestions(paths),
        *_refused(paths),
        *_drafts(paths, projects_file),
    ]


def newest_first(found: list[dict]) -> list[dict]:
    return sorted(found, key=lambda need: -need["at"])


def find(paths: StatePaths, projects_file: Path, need_id: str) -> dict | None:
    """The need the owner tapped, only while it still is what they saw."""
    is_push = need_id.startswith("push:")
    found = pushes_waiting(paths) if is_push else quick(paths, projects_file)
    return next((need for need in found if need["id"] == need_id), None)
