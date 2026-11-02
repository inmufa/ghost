"""Spotted items wait until the chat goes quiet, so a burst becomes one run."""

import json

from ghost.paths import StatePaths

QUIET_SECONDS = 8 * 60
MAX_HOLD_SECONDS = 30 * 60


def _load(paths: StatePaths) -> dict:
    try:
        data = json.loads(paths.held.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def add(paths: StatePaths, project: str, items: list[dict], now: float) -> None:
    held = _load(paths)
    entry = held.setdefault(project, {"items": [], "first": now})
    entry["items"].extend(items)
    entry["last"] = now
    paths.held.write_text(json.dumps(held, ensure_ascii=False))


def ready(paths: StatePaths, now: float) -> dict[str, list[dict]]:
    """Pop the projects whose chat has been quiet long enough or held too long."""
    held = _load(paths)
    done = {
        project: entry["items"]
        for project, entry in held.items()
        if now - entry["last"] >= QUIET_SECONDS
        or now - entry["first"] >= MAX_HOLD_SECONDS
    }
    if done:
        rest = {p: e for p, e in held.items() if p not in done}
        paths.held.write_text(json.dumps(rest, ensure_ascii=False))
    return done
