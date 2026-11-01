import json
import time
from datetime import UTC, datetime, timedelta

from ghost.paths import StatePaths

DAY = timedelta(days=1).total_seconds()


def record(
    paths: StatePaths,
    *,
    project: str,
    kind: str,
    seconds: float,
    outcome: str,
    usage: dict | None = None,
) -> None:
    entry = {
        "ts": time.time(),
        "project": project,
        "kind": kind,
        "seconds": round(seconds),
        "outcome": outcome,
    }
    if usage:
        entry["usage"] = usage
    with paths.runlog.open("a") as log:
        log.write(json.dumps(entry) + "\n")


def entries(paths: StatePaths) -> list[dict]:
    if not paths.runlog.exists():
        return []
    return [json.loads(line) for line in paths.runlog.read_text().splitlines() if line]


def recent(paths: StatePaths, count: int) -> list[dict]:
    return entries(paths)[-count:]


def team_runs_today(paths: StatePaths) -> int:
    since = time.time() - DAY
    return sum(
        1 for e in entries(paths) if e["kind"] == "team_batch" and e["ts"] >= since
    )


def clock(entry: dict) -> str:
    return (
        datetime.fromtimestamp(entry["ts"], tz=UTC).astimezone().strftime("%d.%m %H:%M")
    )


def usage_since(paths: StatePaths, seconds: float) -> dict:
    """Summed token and cost totals of the runs in the last `seconds`."""
    since = time.time() - seconds
    total = {"runs": 0, "tokens_in": 0, "tokens_out": 0, "cached": 0, "cost": 0.0}
    for entry in entries(paths):
        usage = entry.get("usage")
        if entry["ts"] < since or not usage:
            continue
        total["runs"] += 1
        total["tokens_in"] += usage.get("input_tokens", 0) + usage.get(
            "cache_creation_input_tokens", 0
        )
        total["tokens_out"] += usage.get("output_tokens", 0)
        total["cached"] += usage.get("cache_read_input_tokens", 0)
        total["cost"] += usage.get("cost", 0.0)
    return total
