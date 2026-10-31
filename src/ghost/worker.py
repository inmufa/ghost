import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ghost import control, outbox
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import ROOT, Settings

TEMPLATE = ROOT / "workers" / "prompt.md"
TIMEOUT_SECONDS = 3 * 60 * 60
NOTES_LIMIT = 6000
GENERAL_POLICY = ROOT / "workers" / "general_policy.md"


def build_prompt(
    settings: Settings, paths: StatePaths, run_file: Path, name: str
) -> str:
    project = load_projects(settings.projects_file).get(name)
    notes_file = paths.notes / f"{name}.md"
    notes = notes_file.read_text()[:NOTES_LIMIT] if notes_file.exists() else ""
    return TEMPLATE.read_text().format(
        project=name,
        repo=project.repo if project else Path.home(),
        policy=project.policy if project else GENERAL_POLICY.read_text().strip(),
        input_file=run_file,
        notes=notes,
        notes_file=notes_file,
        pending_dir=paths.pending,
        projects_file=settings.projects_file,
    )


def execute(settings: Settings, prompt: str, repo: str) -> str:
    command = [
        settings.CLAUDE_BIN,
        "-p",
        prompt,
        "--autocompact",
        "100000",
        "--dangerously-skip-permissions",
    ]
    try:
        result = subprocess.run(
            command,
            cwd=repo,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return t("worker.timeout")
    return result.stdout or result.stderr or t("worker.empty")


def work(settings: Settings, paths: StatePaths, claimed: Path, name: str) -> str:
    project = load_projects(settings.projects_file).get(name)
    prompt = build_prompt(settings, paths, claimed, name)
    return execute(settings, prompt, project.repo if project else str(Path.home()))


def claim(paths: StatePaths, run_file: Path) -> Path | None:
    if control.is_paused(paths):
        return None
    claimed = paths.runs_active / run_file.name
    try:
        run_file.rename(claimed)
    except FileNotFoundError:
        return None
    return claimed


def run(run_file: Path) -> None:
    settings = Settings()
    paths = StatePaths(settings.STATE_DIR)
    paths.ensure()
    with paths.worker_lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        claimed = claim(paths, run_file)
        if claimed is None:
            return
        name = json.loads(claimed.read_text()).get("project") or "general"
        paths.active_file.write_text(json.dumps({"pid": os.getpid(), "project": name}))
        try:
            report = work(settings, paths, claimed, name)
        except (OSError, KeyError, ValueError) as error:
            report = t("worker.failed", name=name, error=error)
        paths.active_file.unlink(missing_ok=True)
        shutil.move(claimed, paths.runs_done / claimed.name)
    outbox.put(paths, t("report.line", name=name, report=report))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
