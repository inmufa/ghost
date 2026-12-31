import fcntl
import json
import subprocess
import sys
from pathlib import Path

from ghost import files, keys, ledger, saved
from ghost.paths import StatePaths


def spawn_worker(run_file: Path) -> None:
    with (run_file.parent.parent / "worker.log").open("a") as log:
        subprocess.Popen(
            [sys.executable, "-m", "ghost.worker", str(run_file)],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
        )


def launch(paths: StatePaths, payload: dict, project: str | None) -> Path:
    saved.reopen(paths, project)
    run_file = paths.runs / f"{keys.new()}.json"
    body = json.dumps({**payload, "project": project}, ensure_ascii=False, indent=1)
    files.write(run_file, body)
    ledger.create(paths, run_file.stem, project, payload)
    if payload.get("source") == "cli":
        files.write(paths.started / f"{run_file.stem}.json", body)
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
