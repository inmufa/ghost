"""What the owner does in an open window, for the task's chat.

The ghost-link add-on describes the current turn in `turn.json`; `shown.json` beside it
keeps which turn the chat already has, so a restart of the bot goes on from there.
"""

import json
import re
from dataclasses import asdict, dataclass

from ghost import chat, live
from ghost.paths import StatePaths

HIDDEN = "[hidden]"
_SECRET = re.compile(r"[A-Za-z0-9_\-:+=]{20,}")
_KEEP = 4


@dataclass
class Turn:
    id: str
    text: str = ""
    done: bool = False
    answer: str = ""
    reason: str = ""
    from_ghost: bool = False


@dataclass
class Shown:
    turn: str
    message: int = 0
    offset: int = 0
    done: bool = False


def redact(text: str) -> str:
    """Hide what looks like a key or token before it leaves this computer."""

    def cover(match: re.Match) -> str:
        word = match[0]
        mixed = any(c.isdigit() for c in word) and any(c.isalpha() for c in word)
        return word[:_KEEP] + HIDDEN if mixed else word

    return _SECRET.sub(cover, text)


def turn_of(paths: StatePaths, session: str) -> Turn | None:
    try:
        return Turn(**json.loads((paths.live / session / "turn.json").read_text()))
    except (OSError, ValueError, TypeError):
        return None


def shown_of(paths: StatePaths, session: str) -> Shown | None:
    try:
        return Shown(**json.loads((paths.live / session / "shown.json").read_text()))
    except (OSError, ValueError, TypeError):
        return None


def remember(paths: StatePaths, session: str, shown: Shown) -> None:
    file = paths.live / session / "shown.json"
    staging = file.with_suffix(".tmp")
    staging.write_text(json.dumps(asdict(shown)))
    staging.replace(file)


def linked_tasks(paths: StatePaths) -> list[tuple[str, str, str]]:
    """Task, account and session of every window that listens now."""
    return [
        (slug, account, session)
        for slug, item in chat.threads(paths).items()
        for account, session in item["sessions"].items()
        if live.is_linked(paths, session)
    ]
