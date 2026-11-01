import json
import os
import shutil
import signal
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ghost import ledger, runner
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.reminders import TZ


@dataclass(frozen=True)
class StopResult:
    killed: bool
    cancelled: int


def is_paused(paths: StatePaths) -> bool:
    return paths.paused_flag.exists()


def pause(paths: StatePaths) -> None:
    paths.paused_flag.touch()


def resume(paths: StatePaths) -> int:
    paths.paused_flag.unlink(missing_ok=True)
    queued = sorted(paths.runs.glob("*.json"))
    for run_file in queued:
        runner.spawn_worker(run_file)
    return len(queued)


def active_project(paths: StatePaths) -> str | None:
    if not paths.active_file.exists():
        return None
    return json.loads(paths.active_file.read_text()).get("project")


def _kill_active(paths: StatePaths) -> bool:
    if not paths.active_file.exists():
        return False
    active = json.loads(paths.active_file.read_text())
    pid = active["pid"]
    ledger.set_status(paths, active.get("key", ""), "cancelled")
    paths.active_file.unlink(missing_ok=True)
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
    except ProcessLookupError:
        return False
    return True


def stop(paths: StatePaths) -> StopResult:
    queued = sorted(paths.runs.glob("*.json"))
    for run_file in queued:
        shutil.move(run_file, paths.runs_cancelled / run_file.name)
        ledger.set_status(paths, run_file.stem, "cancelled")
    dropped = clear_stack(paths)
    return StopResult(killed=_kill_active(paths), cancelled=len(queued) + dropped)


INTERRUPTIBLE = {"owner"}


def _kind_of(run_file: Path) -> str:
    if not run_file.exists():
        return "owner"
    return json.loads(run_file.read_text()).get("kind") or "owner"


def owner_busy(paths: StatePaths) -> bool:
    """True while an owner command is queued or running on a live worker."""
    files = list(paths.runs.glob("*.json"))
    if runner.is_busy(paths):
        files += paths.runs_active.glob("*.json")
    return any(_kind_of(file) in INTERRUPTIBLE for file in files)


def interrupt_active(paths: StatePaths) -> bool:
    """Kill the running owner command so the stacked messages can go now."""
    if not paths.active_file.exists():
        return False
    key = json.loads(paths.active_file.read_text()).get("key", "")
    run_file = paths.runs_active / f"{key}.json"
    if _kind_of(run_file) not in INTERRUPTIBLE:
        return False
    killed = _kill_active(paths)
    if run_file.exists():
        shutil.move(run_file, paths.runs_cancelled / run_file.name)
    return killed


def stacked(paths: StatePaths) -> list[Path]:
    return sorted(paths.stacked.glob("*.json"))


def stack(paths: StatePaths, entry: dict) -> int:
    """Park an owner message behind the running one; returns the stack size."""
    target = paths.stacked / f"{time.time_ns()}.json"
    staging = target.with_suffix(".tmp")
    staging.write_text(json.dumps(entry))
    staging.rename(target)
    return len(stacked(paths))


def take_stack(paths: StatePaths) -> list[dict]:
    entries = []
    for file in stacked(paths):
        entries.append(json.loads(file.read_text()))
        file.unlink()
    return entries


def clear_stack(paths: StatePaths) -> int:
    files = stacked(paths)
    for file in files:
        file.unlink(missing_ok=True)
    return len(files)


def stamp(text: str, sent_at: float | None) -> str:
    """Prefix a message with its send time so the model knows when it was written."""
    if not sent_at:
        return text
    moment = datetime.fromtimestamp(sent_at, TZ)
    return f"[{moment:%b %d %H:%M}] {text}"


def combine(texts: list[str]) -> str:
    if len(texts) == 1:
        return texts[0]
    numbered = "\n---\n".join(texts)
    return t("stack.combined", texts=numbered)
