"""Team runs wait while the Claude account is at its usage limit, then go together."""

import json
import time
from pathlib import Path

from ghost import control, runner, slots
from ghost.paths import StatePaths
from ghost.prompts import PLAN_KINDS

FULL = 100
UNKNOWN_WAIT = 30 * 60


def _reset(usage: dict, now: float) -> float:
    """When the last full window resets; 0 when none is full."""
    full = [w["resets_at"] for w in usage.values() if w["pct"] >= FULL]
    return max((stamp for stamp in full if stamp > now), default=0.0)


def _read(paths: StatePaths) -> dict:
    try:
        return json.loads(paths.hold_file.read_text())
    except (OSError, ValueError):
        return {}


def start(paths: StatePaths, account: str, usage: dict) -> float:
    """Hold team runs until the reset; returns that moment."""
    now = time.time()
    until = _reset(usage, now) or now + UNKNOWN_WAIT
    paths.hold_file.write_text(json.dumps({"account": account, "until": until}))
    return until


def is_on(paths: StatePaths, account: str) -> bool:
    held = _read(paths)
    return held.get("account") == account and held.get("until", 0) > time.time()


def is_team(run_file: Path) -> bool:
    try:
        return json.loads(run_file.read_text()).get("kind") in PLAN_KINDS
    except (OSError, ValueError):
        return False


def _merge(files: list[Path]) -> Path:
    """One run with the messages of all of them."""
    first, *rest = files
    payload = json.loads(first.read_text())
    for file in rest:
        payload["items"] += json.loads(file.read_text())["items"]
        file.unlink()
    first.write_text(json.dumps(payload, ensure_ascii=False, indent=1))
    return first


def release(paths: StatePaths, account: str) -> None:
    """After the reset, or on another account, start one run per project."""
    if not _read(paths) or is_on(paths, account) or control.is_paused(paths):
        return
    paths.hold_file.unlink(missing_ok=True)
    waiting: dict[str, list[Path]] = {}
    for file in control.queued_runs(paths):
        if is_team(file):
            waiting.setdefault(slots.of_run(file), []).append(file)
    for files in waiting.values():
        runner.spawn_worker(_merge(files))
