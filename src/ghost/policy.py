"""Model, effort and parallel runs, chosen from the task level and the usage limits."""

import time

LEVELS = ("light", "normal", "hard")
ROOMY, TIGHT = 70, 80
RESET_SOON = 15 * 60
MAX_PARALLEL = 3


def _pct(usage: dict, window: str) -> float:
    return float((usage.get(window) or {}).get("pct") or 0)


def pick(level: str, usage: dict, now: float = 0.0) -> tuple[str, str]:
    """(model, effort)"""
    if level == "light":
        return "haiku", "low"
    if level != "hard":
        return "sonnet", "medium"
    five, week = _pct(usage, "five_hour"), _pct(usage, "seven_day")
    left = float((usage.get("five_hour") or {}).get("resets_at") or 0) - (
        now or time.time()
    )
    reset_soon = week < TIGHT and 0 < left < RESET_SOON
    if max(five, week) < ROOMY or reset_soon:
        return "opus", "high"
    return "sonnet", "high"


def parallel(usage: dict) -> int:
    worst = max(_pct(usage, "five_hour"), _pct(usage, "seven_day"))
    return 1 if worst >= TIGHT else MAX_PARALLEL
