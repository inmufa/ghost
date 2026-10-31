import json
import os
import shutil
import signal
from dataclasses import dataclass

from ghost import runner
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
    pid = json.loads(paths.active_file.read_text())["pid"]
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
    return StopResult(killed=_kill_active(paths), cancelled=len(queued))
