import contextlib
import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path

from ghost.paths import StatePaths
from ghost.pending import is_valid_key

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Question:
    key: str
    project: str
    text: str
    options: list[str]


def _parse(file: Path) -> Question:
    raw = json.loads(file.read_text())
    options = [str(option) for option in raw["options"]]
    return Question(file.stem, str(raw["project"]), str(raw["question"]), options)


def _read(paths: StatePaths, key: str) -> Question | None:
    file = paths.questions / f"{key}.json"
    if not is_valid_key(key) or not file.exists():
        return None
    try:
        return _parse(file)
    except (ValueError, KeyError, TypeError):
        # A session wrote it, perhaps wrongly; it must not hold up the others.
        log.warning("unreadable question %s", key)
        file.rename(file.with_suffix(".bad"))
        return None


def waiting(paths: StatePaths) -> list[Question]:
    """All open questions; one that is still being written shows up a look later."""
    found = []
    for file in sorted(paths.questions.glob("*.json")):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            if is_valid_key(file.stem):
                found.append(_parse(file))
    return found


def unannounced(paths: StatePaths) -> list[Question]:
    keys = [file.stem for file in sorted(paths.questions.glob("*.json"))]
    fresh = [k for k in keys if not (paths.announced / f"ask-{k}").exists()]
    return [q for key in fresh if (q := _read(paths, key))]


def mark_announced(paths: StatePaths, key: str) -> None:
    (paths.announced / f"ask-{key}").touch()


def close(paths: StatePaths, key: str) -> Question | None:
    """The question, which then stops waiting; None when it was answered before."""
    question = _read(paths, key)
    if question is None:
        return None
    used = paths.questions / "used"
    used.mkdir(exist_ok=True)
    shutil.move(paths.questions / f"{key}.json", used / f"{key}.json")
    return question


def answer(paths: StatePaths, key: str, index: int) -> tuple[Question, str] | None:
    question = _read(paths, key)
    if question is None or not 0 <= index < len(question.options):
        return None
    close(paths, key)
    return question, question.options[index]
