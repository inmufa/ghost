import json
import shutil
from dataclasses import dataclass

from ghost.paths import StatePaths
from ghost.pending import is_valid_key


@dataclass(frozen=True)
class Question:
    key: str
    project: str
    text: str
    options: list[str]


def _read(paths: StatePaths, key: str) -> Question | None:
    file = paths.questions / f"{key}.json"
    if not is_valid_key(key) or not file.exists():
        return None
    raw = json.loads(file.read_text())
    return Question(key, raw["project"], raw["question"], list(raw["options"]))


def unannounced(paths: StatePaths) -> list[Question]:
    keys = [file.stem for file in sorted(paths.questions.glob("*.json"))]
    fresh = [k for k in keys if not (paths.announced / f"ask-{k}").exists()]
    return [q for key in fresh if (q := _read(paths, key))]


def mark_announced(paths: StatePaths, key: str) -> None:
    (paths.announced / f"ask-{key}").touch()


def answer(paths: StatePaths, key: str, index: int) -> tuple[Question, str] | None:
    question = _read(paths, key)
    if question is None or not 0 <= index < len(question.options):
        return None
    used = paths.questions / "used"
    used.mkdir(exist_ok=True)
    shutil.move(paths.questions / f"{key}.json", used / f"{key}.json")
    return question, question.options[index]
