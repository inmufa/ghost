import json
from datetime import UTC, datetime

from ghost import accounts, models
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import get_settings

FIVE_RESET_AT = 70
WEEK_RESET_AT = 95
DEFAULT_WINDOW = 200_000
IDLE_FIVE = {"pct": 0.0, "resets_at": 0}


def _label(key: str, window: dict, reset_at: int) -> str:
    pct = window["pct"]
    text = t(key, pct=f"{pct:.0f}")
    if pct >= reset_at and window["resets_at"]:
        at = datetime.fromtimestamp(window["resets_at"], tz=UTC).astimezone()
        text += " · " + t("limits.resets", at=at.strftime("%H:%M"))
    return text


def _last_model(paths: StatePaths) -> str:
    """The model of the task's last run, empty when unknown."""
    try:
        return str(json.loads(paths.ctx_file.read_text()).get("model") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def _context(paths: StatePaths) -> str:
    """'ctx N%' of the last run's context window, empty when unknown."""
    try:
        data = json.loads(paths.ctx_file.read_text())
        tokens = int(data.get("tokens") or 0)
        window = int(data.get("window") or 0) or DEFAULT_WINDOW
    except (OSError, ValueError, AttributeError):
        return ""
    return (
        t("limits.ctx", pct=f"{min(tokens / window * 100, 100):.0f}") if tokens else ""
    )


def footer(slot: str = "") -> str:
    """Bold one-line limit status on its own line.

    The weekly percentage is always shown and a missing 5h window counts as 0%.
    Each window adds its reset time once it reaches its *_RESET_AT percentage.
    """
    settings = get_settings()
    paths = StatePaths(settings.STATE_DIR).at(slot)
    found = accounts.active_usage(paths, settings.ACCOUNTS)
    five = found.get("five_hour") or IDLE_FIVE
    parts = [_label("limits.five", five, FIVE_RESET_AT)]
    if week := found.get("seven_day"):
        parts.append(_label("limits.week", week, WEEK_RESET_AT))
    if ctx := _context(paths):
        parts.append(ctx)
    model = _last_model(paths) or models.active(paths, settings.WORKER_MODEL)
    parts.insert(
        0, models.display(model or models.claude_default() or models.DEFAULT_LABEL)
    )
    account = accounts.active(paths, settings.ACCOUNTS)
    if account != next(iter(settings.ACCOUNTS)):
        parts.insert(1, account)
    if slot:
        parts.insert(0, slot)
    return "\n\n<b>" + " · ".join(parts) + "</b>"
