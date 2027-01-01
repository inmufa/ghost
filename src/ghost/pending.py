import contextlib
import hashlib
import re
import shutil
from dataclasses import dataclass

from ghost.paths import StatePaths

CHAT_KEY = re.compile(r"^to_(-?\d+)_")
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


@dataclass(frozen=True)
class Draft:
    key: str
    text: str


def chat_of(key: str) -> int | None:
    """The chat a draft goes to; a ticket's draft goes to the project's approver."""
    match = CHAT_KEY.match(key)
    return int(match[1]) if match else None


def is_valid_key(key: str) -> bool:
    return bool(KEY_PATTERN.match(key))


def drafts(paths: StatePaths) -> list[Draft]:
    found = []
    for file in sorted(paths.pending.glob("*.txt")):
        # Another process may have sent or dropped it at this very moment.
        with contextlib.suppress(FileNotFoundError):
            found.append(Draft(file.stem, file.read_text().strip()))
    return found


def unannounced(paths: StatePaths) -> list[Draft]:
    return [d for d in drafts(paths) if not (paths.announced / d.key).exists()]


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def mark_announced(paths: StatePaths, key: str, text: str = "") -> None:
    (paths.announced / key).write_text(fingerprint(text) if text else "")


def is_unchanged(paths: StatePaths, key: str) -> bool:
    mark = paths.announced / key
    source = paths.pending / f"{key}.txt"
    if not mark.exists() or not source.exists() or not mark.read_text():
        return True
    return mark.read_text() == fingerprint(source.read_text().strip())


def approve(paths: StatePaths, key: str) -> bool:
    source = paths.pending / f"{key}.txt"
    if not is_valid_key(key) or not source.exists() or not is_unchanged(paths, key):
        return False
    shutil.move(source, paths.approved / source.name)
    return True


def cancel(paths: StatePaths, key: str) -> bool:
    source = paths.pending / f"{key}.txt"
    if not is_valid_key(key) or not source.exists():
        return False
    shutil.move(source, paths.sent / f"{key}.cancelled")
    return True
