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
SAME_WINDOW = 600
LIVE_TIMEOUT = 8
_cache: dict[str, tuple[float, dict]] = {}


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


def cached(credentials: Path = CREDENTIALS) -> dict:
    """Live usage of one account, cached for LIVE_TTL seconds per account."""
    now = time.time()
    at, value = _cache.get(str(credentials), (0.0, {}))
    if now - at >= LIVE_TTL:
        value = live(credentials)
        _cache[str(credentials)] = (now, value)
    return value


def current(credentials: Path = CREDENTIALS) -> dict:
    """Usage of one account: its snapshots, and the live numbers where they exist."""
    saved = read(account=credentials.parent)
    return {**saved, **cached(credentials)} if credentials.exists() else saved


def _of_account(snap: dict, account: Path | None) -> bool:
    transcript = snap.get("transcript_path")
    return not account or not transcript or Path(transcript).is_relative_to(account)


def read(
    directory: Path = SNAPSHOTS, now: float | None = None, account: Path | None = None
) -> dict:
    """{window: {pct, resets_at}} of the current limit windows.

    An idle session keeps saving the percentage it saw last, so the newest file can
    be the most outdated one. Usage only grows inside a window: the highest wins.
    """
    now = time.time() if now is None else now
    found: dict[str, dict] = {}
    for file in directory.glob("*.json"):
        try:
            snap = json.loads(file.read_text())
        except (OSError, ValueError):
            continue
        if not _of_account(snap, account):
            continue
        for name in WINDOWS:
            window = (snap.get("rate_limits") or {}).get(name) or {}
            pct, resets_at = window.get("used_percentage"), window.get("resets_at")
            if pct is None or not resets_at or resets_at <= now:
                continue
            best = found.get(name)
            ahead = resets_at - best["resets_at"] if best else SAME_WINDOW + 1
            if ahead > SAME_WINDOW or (
                ahead >= -SAME_WINDOW and float(pct) > best["pct"]
            ):
                found[name] = {"pct": float(pct), "resets_at": resets_at}
    return found
