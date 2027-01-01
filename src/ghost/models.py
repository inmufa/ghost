import json
import re
from pathlib import Path

from ghost.paths import StatePaths

CHOICES = ("opus", "sonnet", "haiku")
DEFAULT_LABEL = "default"
CLAUDE_SETTINGS = Path.home() / ".claude" / "settings.json"


def chosen(paths: StatePaths) -> str:
    if not paths.model_file.exists():
        return ""
    name = paths.model_file.read_text().strip()
    return name if name in CHOICES else ""


def choose(paths: StatePaths, name: str) -> None:
    paths.model_file.write_text(name)


def _task_file(paths: StatePaths, slot: str) -> Path:
    return paths.slots / slot / "model"


def of_task(paths: StatePaths, slot: str) -> str:
    """The model the owner picked for this task alone."""
    try:
        name = _task_file(paths, slot).read_text().strip()
    except OSError:
        return ""
    return name if name in CHOICES else ""


def choose_for(paths: StatePaths, slot: str, name: str) -> None:
    file = _task_file(paths, slot)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(name)


def active(paths: StatePaths, fallback: str = "") -> str:
    return chosen(paths) or fallback


def claude_default(settings_file: Path = CLAUDE_SETTINGS) -> str:
    """The model Claude Code uses when no --model flag is passed."""
    try:
        return str(json.loads(settings_file.read_text()).get("model") or "")
    except (OSError, ValueError, AttributeError):
        return ""


DISPLAY = {"opus": "Opus", "sonnet": "Sonnet", "haiku": "Haiku"}
_ID = re.compile(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?")


def display(name: str) -> str:
    """Title-case name for a model alias or ID; unknown names pass through."""
    key = name.removesuffix("[1m]")
    if found := _ID.fullmatch(key):
        family, *version = found.groups()
        return f"{family.title()} {'.'.join(part for part in version if part)}"
    return DISPLAY.get(key) or name


EFFORTS = ("low", "medium", "high")
PLAN_MODEL = "sonnet"


def effort(paths: StatePaths) -> str:
    if not paths.effort_file.exists():
        return ""
    name = paths.effort_file.read_text().strip()
    return name if name in EFFORTS else ""


def choose_effort(paths: StatePaths, name: str) -> None:
    paths.effort_file.write_text(name)
