import json
import shutil
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ghost import inbox, ledger, runner, slots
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


def request_interrupt(paths: StatePaths) -> bool:
    """Ask the running worker to stop once its current command has finished."""
    if not runner.is_busy(paths) or not paths.active_file.exists():
        return False
    if not paths.interrupt_flag.exists():
        paths.interrupt_flag.touch()
    return True


def queued_runs(paths: StatePaths) -> list[Path]:
    """Runs waiting to start, only this session's when paths are scoped."""
    found = sorted(paths.runs.glob("*.json"))
    return [f for f in found if not paths.slot or slots.of_run(f) == paths.slot]


def stop(paths: StatePaths) -> StopResult:
    queued = queued_runs(paths)
    for run_file in queued:
        shutil.move(run_file, paths.runs_cancelled / run_file.name)
        ledger.set_status(paths, run_file.stem, "cancelled")
    dropped = clear_stack(paths) + len(inbox.take(paths))
    return StopResult(killed=request_interrupt(paths), cancelled=len(queued) + dropped)


INTERRUPTIBLE = {"owner", "question", "team_batch"}


def _kind_of(run_file: Path) -> str:
    if not run_file.exists():
        return "owner"
    return json.loads(run_file.read_text()).get("kind") or "owner"


def owner_busy(paths: StatePaths) -> bool:
    """True while an owner command is queued or running on a live worker."""
    files = queued_runs(paths)
    if runner.is_busy(paths):
        active = paths.runs_active.glob("*.json")
        files += [f for f in active if not paths.slot or slots.of_run(f) == paths.slot]
    return any(_kind_of(file) in INTERRUPTIBLE for file in files)


def interrupt_active(paths: StatePaths) -> bool:
    """Stop the running job at its next safe point so the stack can go next."""
    try:
        kind = json.loads(paths.active_file.read_text()).get("kind") or "owner"
    except (OSError, ValueError):
        return False
    return kind in INTERRUPTIBLE and request_interrupt(paths)


def stacked(paths: StatePaths) -> list[Path]:
    return sorted(paths.stacked.glob("*.json"))


def stack(paths: StatePaths, entry: dict) -> int:
    """Park an owner message behind the running one; returns the stack size."""
    target = paths.stacked / f"{time.time_ns()}.json"
    staging = target.with_suffix(".tmp")
    staging.write_text(json.dumps(entry))
    staging.rename(target)
    return len(stacked(paths))


def peek_stack(paths: StatePaths) -> list[dict]:
    return [json.loads(file.read_text()) for file in stacked(paths)]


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
