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
