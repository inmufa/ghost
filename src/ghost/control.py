import json
import os
import shutil
import signal
from dataclasses import dataclass

from ghost import ledger, runner
from ghost.locales import t
from ghost.paths import StatePaths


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
    return StopResult(killed=_kill_active(paths), cancelled=len(queued))


INTERRUPTIBLE = {"owner"}


def interrupt(paths: StatePaths) -> list[str]:
    """Cancel unfinished owner commands and return their texts, oldest first."""
    files = sorted(paths.runs.glob("*.json")) + sorted(paths.runs_active.glob("*.json"))
    texts: list[str] = []
    for run_file in sorted(files, key=lambda file: file.stem):
        payload = json.loads(run_file.read_text())
        if (payload.get("kind") or "owner") not in INTERRUPTIBLE:
            continue
        if run_file.parent == paths.runs_active:
            if not _kill_if_active(paths, run_file.stem):
                continue
        else:
            ledger.set_status(paths, run_file.stem, "cancelled")
        shutil.move(run_file, paths.runs_cancelled / run_file.name)
        texts.append(payload.get("text", ""))
    return texts


def _kill_if_active(paths: StatePaths, key: str) -> bool:
    if not paths.active_file.exists():
        return False
    if json.loads(paths.active_file.read_text()).get("key") != key:
        return False
    _kill_active(paths)
    return True


def combine(earlier: list[str], text: str) -> str:
    if not earlier:
        return text
    return t("interrupt.combined", earlier="\n---\n".join(earlier), text=text)
