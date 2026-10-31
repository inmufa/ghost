import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from ghost import control, ledger, notes, outbox, plans, runlog, tokens, worktree
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import ROOT, Settings

WORKERS = ROOT / "workers"
TIMEOUT_SECONDS = 3 * 60 * 60
NOTES_LIMIT = 6000
PLAN_KINDS = frozenset({"team_batch"})
QUESTION_KINDS = frozenset({"question"})
QUESTION_MODEL = "haiku"
READ_ONLY_TOOLS = (
    "Read Grep Glob Bash(git log:*) Bash(git diff:*) Bash(git status:*) "
    "Bash(git show:*) Bash(glab issue view:*) Bash(glab mr view:*) "
    "Bash(gh issue view:*) Bash(gh pr view:*) Bash(glab issue list:*) "
    "Bash(glab mr list:*) Bash(gh issue list:*) Bash(gh pr list:*)"
)


def flags(*, plan_mode: bool, model: str = "") -> list[str]:
    extra = ["--model", model] if model else []
    if plan_mode:
        return [
            "--permission-mode",
            "plan",
            "--allowedTools",
            READ_ONLY_TOOLS,
            *extra,
        ]
    return ["--dangerously-skip-permissions", *extra]


def template_for(kind: str) -> str:
    if kind in PLAN_KINDS:
        return "plan.md"
    return "question.md" if kind in QUESTION_KINDS else "prompt.md"


def repo_of(settings: Settings, name: str) -> str:
    project = load_projects(settings.projects_file).get(name)
    return project.repo if project else str(Path.home())


def orders_text(orders: tuple[dict, ...]) -> str:
    return "\n".join(
        "- " + "; ".join(f"{key}: {value}" for key, value in order.items())
        for order in orders
    )


def build_prompt(
    settings: Settings,
    paths: StatePaths,
    run_file: Path,
    name: str,
    *,
    kind: str,
    repo: str,
) -> str:
    project = load_projects(settings.projects_file).get(name)
    notes_file = paths.notes / f"{name}.md"
    text = notes_file.read_text() if notes_file.exists() else ""
    template = WORKERS / template_for(kind)
    general = (WORKERS / "general_policy.md").read_text().strip()
    return template.read_text().format(
        project=name,
        repo=repo,
        orders=orders_text(project.orders) if project else "",
        health=project.health_url if project else "",
        tier=project.reply_tier if project else "draft",
        auto_dir=paths.auto,
        stage_file=paths.stages / run_file.stem,
        questions_dir=paths.questions,
        policy=project.policy if project else general,
        input_file=run_file,
        notes=notes.digest(text, NOTES_LIMIT),
        notes_file=notes_file,
        pending_dir=paths.pending,
        projects_file=settings.projects_file,
    )


def execute(
    settings: Settings,
    prompt: str,
    repo: str,
    *,
    kind: str,
    project: str = "",
) -> tuple[str, str]:
    read_only = kind in PLAN_KINDS | QUESTION_KINDS
    model = QUESTION_MODEL if kind in QUESTION_KINDS else ""
    command = [
        settings.CLAUDE_BIN,
        "-p",
        prompt,
        "--autocompact",
        "100000",
        *flags(plan_mode=read_only, model=model),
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
            env=tokens.worker_env(settings.TOKENS_DIR, project),
        )
    except subprocess.TimeoutExpired:
        return t("worker.timeout"), "timeout"
    text = result.stdout or result.stderr
    return (text, "ok") if text else (t("worker.empty"), "empty")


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
    settings: Settings, paths: StatePaths, claimed: Path, name: str, *, kind: str
) -> tuple[str, str]:
    project = load_projects(settings.projects_file).get(name)
    base = project.repo if project else str(Path.home())
    isolated = bool(project and project.worktree and kind not in QUESTION_KINDS)
    with worktree.checkout(
        base, paths.worktrees / claimed.stem, enabled=isolated
    ) as repo:
        prompt = build_prompt(settings, paths, claimed, name, kind=kind, repo=repo)
        return execute(settings, prompt, repo, kind=kind, project=name)


def finish(
    paths: StatePaths,
    claimed: Path,
    name: str,
    report: str,
    *,
    as_plan: bool,
    head: str = "",
) -> None:
    paths.active_file.unlink(missing_ok=True)
    items = json.loads(claimed.read_text()).get("items", [])
    shutil.move(claimed, paths.runs_done / claimed.name)
    if as_plan:
        plans.save(paths, claimed.stem, name, report, items, head)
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
        kind = payload.get("kind") or "owner"
        active = {"pid": os.getpid(), "project": name, "key": claimed.stem}
        paths.active_file.write_text(json.dumps(active))
        ledger.set_status(paths, claimed.stem, "running")
        started = time.time()
        try:
            report, outcome = work(settings, paths, claimed, name, kind=kind)
            as_plan = kind in PLAN_KINDS and outcome == "ok"
        except (OSError, KeyError, ValueError) as error:
            report, outcome, as_plan = (
                t("worker.failed", name=name, error=error),
                "crashed",
                False,
            )
        head = worktree.head(repo_of(settings, name))
        finish(paths, claimed, name, report, as_plan=as_plan, head=head)
        ledger.set_status(paths, claimed.stem, "plan" if as_plan else outcome)
        runlog.record(
            paths,
            project=name,
            kind=kind,
            seconds=time.time() - started,
            outcome=outcome,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
