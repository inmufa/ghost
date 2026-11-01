"""Claude plan limits (5h session, weekly) from the statusline snapshots."""

import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path

SNAPSHOTS = Path.home() / ".claude" / "state" / "session-budget"
CREDENTIALS = Path.home() / ".claude" / ".credentials.json"
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
WINDOWS = ("five_hour", "seven_day")
LIVE_TTL = 60
LIVE_TIMEOUT = 8
_cache: dict = {"at": 0.0, "value": {}}


def live(credentials: Path = CREDENTIALS) -> dict:
    """{window: {pct, resets_at}} straight from the account usage endpoint, {} on any failure."""
    try:
        token = json.loads(credentials.read_text())["claudeAiOauth"]["accessToken"]
        request = urllib.request.Request(
            USAGE_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "anthropic-beta": "oauth-2025-04-20",
                "User-Agent": "claude-code/2",
            },
        )
        with urllib.request.urlopen(request, timeout=LIVE_TIMEOUT) as response:  # noqa: S310
            data = json.load(response)
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    found = {}
    try:
        for name in WINDOWS:
            window = data.get(name) or {}
            pct, reset = window.get("utilization"), window.get("resets_at")
            if pct is None or not reset:
                continue
            stamp = datetime.fromisoformat(reset).timestamp()
            found[name] = {"pct": float(pct), "resets_at": stamp}
    except (ValueError, TypeError):
        return {}
    return found


def current() -> dict:
    """Live account usage (cached for LIVE_TTL seconds) over the newest snapshots."""
    now = time.time()
    if now - _cache["at"] >= LIVE_TTL:
        _cache.update(at=now, value=live())
    return {**read(), **_cache["value"]}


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
