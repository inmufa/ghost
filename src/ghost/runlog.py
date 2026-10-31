import json
import time
from datetime import UTC, datetime, timedelta

from ghost.paths import StatePaths

DAY = timedelta(days=1).total_seconds()


def record(
    paths: StatePaths, *, project: str, kind: str, seconds: float, outcome: str
) -> None:
    entry = {
        "ts": time.time(),
        "project": project,
        "kind": kind,
        "seconds": round(seconds),
        "outcome": outcome,
    }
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
