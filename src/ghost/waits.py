"""Background waits: a shell check polled at zero token cost until it passes, fails or times out."""

import json
import re
import time
from dataclasses import asdict, dataclass

from ghost import keys
from ghost.paths import StatePaths

MIN_EVERY = 30
MAX_TIMEOUT = 24 * 3600
MAX_ACTIVE = 20
OUTPUT_TAIL = 600


@dataclass
class Wait:
    id: str
    project: str
    check: str
    say: str
    every: int
    deadline: float
    until: str = ""
    fail: str = ""
    then: str = ""
    next_at: float = 0.0
    tries: int = 0


def add(  # noqa: PLR0913
    paths: StatePaths,
    *,
    project: str,
    check: str,
    say: str,
    every: int,
    timeout: int,
    until: str = "",
    fail: str = "",
    then: str = "",
) -> Wait:
    if len(active(paths)) >= MAX_ACTIVE:
        msg = "too many active waits"
        raise ValueError(msg)
    for pattern in (until, fail):
        try:
            re.compile(pattern)
        except re.error as error:
            msg = f"bad pattern {pattern!r}: {error}"
            raise ValueError(msg) from error
    now = time.time()
    wait = Wait(
        id=keys.new(),
        project=project,
        check=check,
        say=say,
        every=max(every, MIN_EVERY),
        deadline=now + min(timeout, MAX_TIMEOUT),
        until=until,
        fail=fail,
        then=then,
        next_at=now,
    )
    save(paths, wait)
    return wait


def save(paths: StatePaths, wait: Wait) -> None:
    target = paths.waits / f"{wait.id}.json"
    staging = target.with_suffix(".tmp")
    staging.write_text(json.dumps(asdict(wait), ensure_ascii=False))
    staging.rename(target)


def active(paths: StatePaths) -> list[Wait]:
    found = []
    for file in sorted(paths.waits.glob("*.json")):
        try:
            found.append(Wait(**json.loads(file.read_text())))
        except (OSError, ValueError, TypeError):
            continue
    return found


def due(paths: StatePaths, now: float) -> list[Wait]:
    return [w for w in active(paths) if w.next_at <= now]


def remove(paths: StatePaths, wait_id: str) -> bool:
    if not wait_id.isdigit():
        return False
    file = paths.waits / f"{wait_id}.json"
    existed = file.exists()
    file.unlink(missing_ok=True)
    return existed


def verdict(wait: Wait, code: int, output: str, now: float) -> str:
    """'done', 'failed', 'timeout' or '' (keep waiting)."""
    if wait.fail and re.search(wait.fail, output, re.IGNORECASE):
        return "failed"
    passed = re.search(wait.until, output, re.IGNORECASE) if wait.until else code == 0
    if passed:
        return "done"
    return "timeout" if now >= wait.deadline else ""


def tail(output: str) -> str:
    return output.strip()[-OUTPUT_TAIL:]
