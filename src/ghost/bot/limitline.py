import time
from datetime import UTC, datetime

from ghost import limits
from ghost.locales import t

DAY = 86400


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
    """Bold one-line limit status, preceded by an empty line.

    Shows the 5h window and the weekly one; a missing 5h window reads as idle.
    """
    found = limits.read()
    five, week = found.get("five_hour"), found.get("seven_day")
    if five and week:
        line = (
            t("limits.footer", **_when(five))
            + " · "
            + t("limits.footer_week", **_when(week))
        )
        line = line.replace("</b> · <b>", " · ")
    elif five:
        line = t("limits.footer", **_when(five))
    elif week:
        line = t("limits.footer_idle", **_when(week))
    else:
        line = t("limits.footer_none")
    return "\n\n" + line
