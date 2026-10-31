import re
import shutil
from dataclasses import dataclass

from ghost.paths import StatePaths

KEY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


@dataclass(frozen=True)
class Draft:
    key: str
    text: str


def is_valid_key(key: str) -> bool:
    return bool(KEY_PATTERN.match(key))


def drafts(paths: StatePaths) -> list[Draft]:
    return [
        Draft(file.stem, file.read_text().strip())
        for file in sorted(paths.pending.glob("*.txt"))
    ]


def unannounced(paths: StatePaths) -> list[Draft]:
    return [d for d in drafts(paths) if not (paths.announced / d.key).exists()]


def mark_announced(paths: StatePaths, key: str) -> None:
    (paths.announced / key).touch()


def approve(paths: StatePaths, key: str) -> bool:
    source = paths.pending / f"{key}.txt"
    if not is_valid_key(key) or not source.exists():
        return False
    shutil.move(source, paths.approved / source.name)
    return True


def cancel(paths: StatePaths, key: str) -> bool:
    source = paths.pending / f"{key}.txt"
    if not is_valid_key(key) or not source.exists():
        return False
    shutil.move(source, paths.sent / f"{key}.cancelled")
    return True
