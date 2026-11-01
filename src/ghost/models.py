import json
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


def active(paths: StatePaths, fallback: str = "") -> str:
    return chosen(paths) or fallback


def claude_default(settings_file: Path = CLAUDE_SETTINGS) -> str:
    """The model Claude Code uses when no --model flag is passed."""
    try:
        return str(json.loads(settings_file.read_text()).get("model") or "")
    except (OSError, ValueError, AttributeError):
        return ""


DISPLAY = {"opus": "Opus 5.5", "sonnet": "Sonnet 5.5", "haiku": "Haiku 5.5"}
_IDS = {
    "claude-opus-5-5": "Opus 5.5",
    "claude-sonnet-5-5": "Sonnet 5.5",
    "claude-haiku-5-5": "Haiku 5.5",
    "claude-fable-5-1": "Fable 5.1",
}


def display(name: str) -> str:
    """Title-case name for a model alias or ID; unknown names pass through."""
    key = name.removesuffix("[1m]")
    return DISPLAY.get(key) or _IDS.get(key) or name


EFFORTS = ("low", "medium", "high")
PLAN_MODEL = "sonnet"


def effort(paths: StatePaths) -> str:
    if not paths.effort_file.exists():
        return ""
    name = paths.effort_file.read_text().strip()
    return name if name in EFFORTS else ""


def choose_effort(paths: StatePaths, name: str) -> None:
    paths.effort_file.write_text(name)
