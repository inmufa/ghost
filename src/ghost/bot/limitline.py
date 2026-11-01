import time
from datetime import UTC, datetime

from ghost import limits
from ghost.locales import t


def footer() -> str:
    """Bold one-line 5h limit and reset time, preceded by an empty line."""
    window = limits.read().get("five_hour")
    if not window:
        return ""
    left = max(int(window["resets_at"] - time.time()), 0)
    at = datetime.fromtimestamp(window["resets_at"], tz=UTC).astimezone()
    line = t(
        "limits.footer",
        pct=f"{window['pct']:.0f}",
        at=at.strftime("%H:%M"),
        left=f"{left // 3600}h{left % 3600 // 60:02d}m",
    )
    return f"\n\n{line}"
