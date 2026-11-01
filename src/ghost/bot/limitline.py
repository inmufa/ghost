from datetime import UTC, datetime

from ghost import limits
from ghost.locales import t

FIVE_RESET_AT = 70
WEEK_RESET_AT = 95
IDLE_FIVE = {"pct": 0.0, "resets_at": 0}


def _label(key: str, window: dict, reset_at: int) -> str:
    pct = window["pct"]
    text = t(key, pct=f"{pct:.0f}")
    if pct >= reset_at and window["resets_at"]:
        at = datetime.fromtimestamp(window["resets_at"], tz=UTC).astimezone()
        text += " · " + t("limits.resets", at=at.strftime("%H:%M"))
    return text


def footer() -> str:
    """Bold one-line limit status on its own line.

    The weekly percentage is always shown and a missing 5h window counts as 0%.
    Each window adds its reset time once it reaches its *_RESET_AT percentage.
    """
    found = limits.read()
    five = found.get("five_hour") or IDLE_FIVE
    parts = [_label("limits.five", five, FIVE_RESET_AT)]
    if week := found.get("seven_day"):
        parts.append(_label("limits.week", week, WEEK_RESET_AT))
    return "\n<b>" + " · ".join(parts) + "</b>"
