"""Claude plan limits (5h session, weekly) from the statusline snapshots."""

import json
import time
from pathlib import Path

SNAPSHOTS = Path.home() / ".claude" / "state" / "session-budget"
WINDOWS = ("five_hour", "seven_day")


def read(directory: Path = SNAPSHOTS, now: float | None = None) -> dict:
    """Newest known {window: {pct, resets_at}} per limit window."""
    now = time.time() if now is None else now
    found: dict[str, tuple[float, dict]] = {}
    for file in directory.glob("*.json"):
        try:
            snap = json.loads(file.read_text())
        except (OSError, ValueError):
            continue
        taken = float(snap.get("_snapshot_at") or 0)
        for name in WINDOWS:
            window = (snap.get("rate_limits") or {}).get(name) or {}
            pct, resets_at = window.get("used_percentage"), window.get("resets_at")
            if pct is None or not resets_at or resets_at <= now:
                continue
            if name not in found or taken > found[name][0]:
                found[name] = (taken, {"pct": float(pct), "resets_at": resets_at})
    return {name: value for name, (_, value) in found.items()}
