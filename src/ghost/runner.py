import fcntl
import json
import subprocess
import sys
import time
from pathlib import Path

from ghost import ledger
from ghost.paths import StatePaths


def spawn_worker(run_file: Path) -> None:
    subprocess.Popen(
        [sys.executable, "-m", "ghost.worker", str(run_file)],
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def launch(paths: StatePaths, payload: dict, project: str | None) -> Path:
    run_file = paths.runs / f"{time.time_ns()}.json"
    body = json.dumps({**payload, "project": project}, ensure_ascii=False, indent=1)
    run_file.write_text(body)
    ledger.create(paths, run_file.stem, project, payload)
    spawn_worker(run_file)
    return run_file


def is_busy(paths: StatePaths) -> bool:
    with paths.worker_lock.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(lock, fcntl.LOCK_UN)
    return False
