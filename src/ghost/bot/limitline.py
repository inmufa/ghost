import time
from datetime import UTC, datetime

from ghost import limits
from ghost.locales import t

DAY = 86400
WEEK_SHOWN_AT = 95


def _span(seconds: int) -> str:
    if seconds < DAY:
        return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"
    return f"{seconds // DAY}d{seconds % DAY // 3600}h"


def _when(window: dict) -> dict:
    left = max(int(window["resets_at"] - time.time()), 0)
    at = datetime.fromtimestamp(window["resets_at"], tz=UTC).astimezone()
    return {
        "pct": f"{window['pct']:.0f}",
        "at": at.strftime("%H:%M"),
        "left": _span(left),
    }


def footer() -> str:
    """Bold one-line limit status on its own line.

    Shows the 5h window; the weekly one joins it once it reaches WEEK_SHOWN_AT.
    """
    found = limits.read()
    five, week = found.get("five_hour"), found.get("seven_day")
    line = t("limits.footer", **_when(five)) if five else t("limits.footer_idle")
    if week and week["pct"] >= WEEK_SHOWN_AT:
        line = (line + " · " + t("limits.footer_week", **_when(week))).replace(
            "</b> · <b>", " · "
        )
    return "\n" + line
