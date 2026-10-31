import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ghost import control, outbox, plans
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import ROOT, Settings

WORKERS = ROOT / "workers"
TIMEOUT_SECONDS = 3 * 60 * 60
NOTES_LIMIT = 6000
PLAN_KINDS = frozenset({"team_batch"})
READ_ONLY_TOOLS = (
    "Read Grep Glob Bash(git log:*) Bash(git diff:*) Bash(git status:*) "
    "Bash(git show:*) Bash(glab issue view:*) Bash(glab mr view:*) "
    "Bash(gh issue view:*) Bash(gh pr view:*)"
)


def flags(*, plan_mode: bool) -> list[str]:
    if plan_mode:
        return ["--permission-mode", "plan", "--allowedTools", READ_ONLY_TOOLS]
    return ["--dangerously-skip-permissions"]


def build_prompt(
    settings: Settings, paths: StatePaths, run_file: Path, name: str, *, plan_mode: bool
) -> str:
    project = load_projects(settings.projects_file).get(name)
    notes_file = paths.notes / f"{name}.md"
    notes = notes_file.read_text()[:NOTES_LIMIT] if notes_file.exists() else ""
    template = WORKERS / ("plan.md" if plan_mode else "prompt.md")
    general = (WORKERS / "general_policy.md").read_text().strip()
    return template.read_text().format(
        project=name,
        repo=project.repo if project else Path.home(),
        policy=project.policy if project else general,
        input_file=run_file,
        notes=notes,
        notes_file=notes_file,
        pending_dir=paths.pending,
        projects_file=settings.projects_file,
    )


def execute(settings: Settings, prompt: str, repo: str, *, plan_mode: bool) -> str:
    command = [
        settings.CLAUDE_BIN,
        "-p",
        prompt,
        "--autocompact",
        "100000",
        *flags(plan_mode=plan_mode),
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


def claim(paths: StatePaths, run_file: Path) -> Path | None:
    if control.is_paused(paths):
        return None
    claimed = paths.runs_active / run_file.name
    try:
        run_file.rename(claimed)
    except FileNotFoundError:
        return None
    return claimed


def work(
    settings: Settings, paths: StatePaths, claimed: Path, name: str, *, plan_mode: bool
) -> str:
    project = load_projects(settings.projects_file).get(name)
    prompt = build_prompt(settings, paths, claimed, name, plan_mode=plan_mode)
    repo = project.repo if project else str(Path.home())
    return execute(settings, prompt, repo, plan_mode=plan_mode)


def finish(
    paths: StatePaths, claimed: Path, name: str, report: str, *, as_plan: bool
) -> None:
    paths.active_file.unlink(missing_ok=True)
    items = json.loads(claimed.read_text()).get("items", [])
    shutil.move(claimed, paths.runs_done / claimed.name)
    if as_plan:
        plans.save(paths, claimed.stem, name, report, items)
    else:
        outbox.put(paths, t("report.line", name=name, report=report))


def run(run_file: Path) -> None:
    settings = Settings()
    paths = StatePaths(settings.STATE_DIR)
    paths.ensure()
    with paths.worker_lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        claimed = claim(paths, run_file)
        if claimed is None:
            return
        payload = json.loads(claimed.read_text())
        name = payload.get("project") or "general"
        plan_mode = payload.get("kind") in PLAN_KINDS
        paths.active_file.write_text(json.dumps({"pid": os.getpid(), "project": name}))
        try:
            report = work(settings, paths, claimed, name, plan_mode=plan_mode)
            as_plan = plan_mode
        except (OSError, KeyError, ValueError) as error:
            report, as_plan = t("worker.failed", name=name, error=error), False
        finish(paths, claimed, name, report, as_plan=as_plan)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
