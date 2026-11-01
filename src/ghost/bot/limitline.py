import time
from datetime import UTC, datetime

from ghost import limits
from ghost.locales import t


def _when(window: dict) -> dict:
    left = max(int(window["resets_at"] - time.time()), 0)
    at = datetime.fromtimestamp(window["resets_at"], tz=UTC).astimezone()
    return {
        "pct": f"{window['pct']:.0f}",
        "at": at.strftime("%H:%M"),
        "left": f"{left // 3600}h{left % 3600 // 60:02d}m",
    }


def footer() -> str:
    """Bold one-line limit status, preceded by an empty line.

    Shows the 5h window; without one, says so and adds the weekly window.
    """
    found = limits.read()
    if "five_hour" in found:
        return "\n\n" + t("limits.footer", **_when(found["five_hour"]))
    if "seven_day" in found:
        return "\n\n" + t("limits.footer_idle", **_when(found["seven_day"]))
    return "\n\n" + t("limits.footer_none")
