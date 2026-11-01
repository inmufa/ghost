import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from ghost import (
    activity,
    chat,
    control,
    ledger,
    models,
    notes,
    outbox,
    plans,
    runlog,
    tg_bridge,
    tokens,
    worktree,
)
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.reminders import TZ
from ghost.settings import ROOT, Settings

WORKERS = ROOT / "workers"
TIMEOUT_SECONDS = 3 * 60 * 60
AUTOCOMPACT_TOKENS = "100000"
NOTES_LIMIT = 3000
PLAN_KINDS = frozenset({"team_batch"})
QUESTION_KINDS = frozenset({"question"})
QUESTION_MODEL = "haiku"
TG_CMD = f"{Path.home()}/.local/share/ghost/venv/bin/python -m ghost.tg"
READ_ONLY_TOOLS = (
    "Read Grep Glob Bash(git log:*) Bash(git diff:*) Bash(git status:*) "
    "Bash(git show:*) Bash(glab issue view:*) Bash(glab mr view:*) "
    "Bash(gh issue view:*) Bash(gh pr view:*) Bash(glab issue list:*) "
    "Bash(glab mr list:*) Bash(gh issue list:*) Bash(gh pr list:*)"
)


MCP_KEEP = ("synapsse",)
CLAUDE_JSON = Path.home() / ".claude.json"


def lean_flags(state_dir: Path, source: Path = CLAUDE_JSON) -> list[str]:
    """Cut the per-turn baseline: no claude.ai connectors, no skill listing.

    Only MCP servers named in MCP_KEEP are loaded (written to a private file so no
    credentials are copied into the repo). Every turn re-reads this baseline.
    """
    try:
        servers = json.loads(source.read_text()).get("mcpServers") or {}
    except (OSError, ValueError, AttributeError):
        servers = {}
    kept = {name: servers[name] for name in MCP_KEEP if name in servers}
    target = state_dir / "worker-mcp.json"
    target.write_text(json.dumps({"mcpServers": kept}))
    target.chmod(0o600)
    return [
        "--strict-mcp-config",
        "--mcp-config",
        str(target),
        "--disable-slash-commands",
    ]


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


def template_for(kind: str, *, resume: bool = False) -> str:
    if resume:
        return "resume.md"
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


def build_prompt(  # noqa: PLR0913
    settings: Settings,
    paths: StatePaths,
    run_file: Path,
    name: str,
    *,
    kind: str,
    repo: str,
    resume: bool = False,
) -> str:
    project = load_projects(settings.projects_file).get(name)
    notes_file = paths.notes / f"{name}.md"
    text = notes_file.read_text() if notes_file.exists() else ""
    template = WORKERS / template_for(kind, resume=resume)
    general = (WORKERS / "general_policy.md").read_text().strip()
    return template.read_text().format(
        project=name,
        repo=repo,
        orders=orders_text(project.orders) if project else "",
        health=project.health_url if project else "",
        tier=project.reply_tier if project else "draft",
        auto_dir=paths.auto,
        questions_dir=paths.questions,
        policy=project.policy if project else general,
        input_file=run_file,
        notes=notes.digest(text, NOTES_LIMIT),
        notes_file=notes_file,
        pending_dir=paths.pending,
        projects_file=settings.projects_file,
        tg_cmd=TG_CMD,
        now=datetime.now(TZ).strftime("%a %b %d %H:%M"),
    )


def worker_model(settings: Settings) -> str:
    return models.active(StatePaths(settings.STATE_DIR), settings.WORKER_MODEL)


def execute(  # noqa: PLR0913
    settings: Settings,
    prompt: str,
    repo: str,
    *,
    kind: str,
    project: str = "",
    activity_file: Path | None = None,
    usage_file: Path | None = None,
    session_file: Path | None = None,
    resume: str = "",
) -> tuple[str, str]:
    read_only = kind in PLAN_KINDS | QUESTION_KINDS
    model = QUESTION_MODEL if kind in QUESTION_KINDS else worker_model(settings)
    command = [
        settings.CLAUDE_BIN,
        "-p",
        prompt,
        "--autocompact",
        AUTOCOMPACT_TOKENS,
        *flags(plan_mode=read_only, model=model),
        *lean_flags(settings.STATE_DIR),
        *(["--resume", resume] if resume else []),
    ]
    try:
        text = stream(
            command, repo, settings, project, activity_file, usage_file, session_file
        )
    except subprocess.TimeoutExpired:
        return t("worker.timeout"), "timeout"
    return (text, "ok") if text else (t("worker.empty"), "empty")


def stream(  # noqa: PLR0913, PLR0917
    command: list[str],
    repo: str,
    settings: Settings,
    project: str,
    activity_file: Path | None,
    usage_file: Path | None = None,
    session_file: Path | None = None,
) -> str:
    """Run claude with stream-json, publish what it is doing, return its result."""
    errors = tempfile.TemporaryFile(mode="w+")  # noqa: SIM115 - closed in finally
    proc = subprocess.Popen(
        [*command, "--output-format", "stream-json", "--verbose"],
        cwd=repo,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=errors,
        text=True,
        env=tokens.worker_env(settings.TOKENS_DIR, project),
    )
    timer = threading.Timer(TIMEOUT_SECONDS, proc.kill)
    timer.start()
    result = None
    ctx_file = StatePaths(settings.STATE_DIR).ctx_file
    try:
        for line in proc.stdout:
            done = activity.result_of(line)
            if done is not None:
                result = done
                _save_context(ctx_file, window=activity.window_of(line))
                spent = activity.usage_of(line)
                if spent and usage_file:
                    usage_file.write_text(json.dumps(spent))
                if session_file:
                    session_file.write_text(activity.session_of(line))
                continue
            event = _event(line)
            if tokens_now := activity.context_of(event):
                _save_context(ctx_file, tokens=tokens_now)
            if activity_file:
                _log_entries(activity_file, activity.entries_of(event))
            label = activity.of_event(event)
            if label and activity_file:
                activity_file.write_text(label)
        proc.wait()
        fired = not timer.is_alive()
    finally:
        timer.cancel()
        proc.stdout.close()
        errors.seek(0)
        failure = errors.read()
        errors.close()
    if fired and result is None:
        raise subprocess.TimeoutExpired(command, TIMEOUT_SECONDS)
    return result if result is not None else failure


def _save_context(file: Path, **fields: int) -> None:
    """Remember the latest context size / window for the bot footer."""
    try:
        data = json.loads(file.read_text())
    except (OSError, ValueError):
        data = {}
    data.update({key: value for key, value in fields.items() if value})
    file.write_text(json.dumps(data))


def _log_entries(activity_file: Path, entries: list[dict]) -> None:
    """Append chat entries to the run's stream log, one JSON object per line."""
    if not entries:
        return
    with activity_file.with_name(activity_file.name + ".log").open("a") as log:
        log.writelines(json.dumps(entry) + "\n" for entry in entries)


def _event(line: str) -> dict:
    try:
        event = json.loads(line)
    except ValueError:
        return {}
    return event if isinstance(event, dict) else {}


def _take_usage(paths: StatePaths, key: str) -> dict | None:
    file = paths.usage / f"{key}.json"
    try:
        usage = json.loads(file.read_text())
    except (OSError, ValueError):
        return None
    file.unlink(missing_ok=True)
    return usage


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
        threaded = kind == "owner" or kind in QUESTION_KINDS
        sid = chat.session(paths, name) if threaded else ""
        session_file = paths.usage / f"{claimed.stem}.session"
        common = {
            "kind": kind,
            "project": name,
            "activity_file": paths.activity / claimed.stem,
            "usage_file": paths.usage / f"{claimed.stem}.json",
            "session_file": session_file,
        }
        if compact_of(claimed) and sid:
            return compact(settings, paths, claimed, name, sid, repo, common)
        if sid:
            prompt = build_prompt(
                settings, paths, claimed, name, kind=kind, repo=repo, resume=True
            )
            report, outcome = execute(settings, prompt, repo, resume=sid, **common)
            if outcome == "ok":
                _keep(paths, name, session_file)
                return report, outcome
            chat.drop(paths, name)  # stale thread: start fresh below
        prompt = build_prompt(settings, paths, claimed, name, kind=kind, repo=repo)
        seed = chat.summary(paths, name) if threaded else ""
        if seed:
            prompt = f"Summary of the earlier conversation:\n{seed}\n\n{prompt}"
        report, outcome = execute(settings, prompt, repo, **common)
        if threaded and outcome == "ok":
            _keep(paths, name, session_file)
        session_file.unlink(missing_ok=True)
        return report, outcome


def compact_of(claimed: Path) -> bool:
    try:
        return bool(json.loads(claimed.read_text()).get("compact"))
    except (OSError, ValueError, AttributeError):
        return False


def compact(  # noqa: PLR0913, PLR0917
    settings: Settings,
    paths: StatePaths,
    claimed: Path,
    name: str,
    sid: str,
    repo: str,
    common: dict,
) -> tuple[str, str]:
    """Summarise the resumed thread, then restart it from that summary only."""
    focus = json.loads(claimed.read_text()).get("text", "")
    prompt = (
        "Compact this conversation. Write a dense summary that a fresh session can "
        "continue from: owner decisions and standing orders, open tasks with state "
        "and links, branches/MRs, pending questions, key facts. No pleasantries. "
        f"Do not run tools or change anything. Owner note: {focus}"
    )
    report, outcome = execute(settings, prompt, repo, resume=sid, **common)
    if outcome == "ok" and report.strip():
        chat.compacted(paths, name, report.strip())
    common["session_file"].unlink(missing_ok=True)
    return report, outcome


def _keep(paths: StatePaths, name: str, session_file: Path) -> None:
    try:
        chat.remember(paths, name, session_file.read_text().strip())
    except OSError:
        return
    finally:
        session_file.unlink(missing_ok=True)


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
    payload = json.loads(claimed.read_text())
    items = payload.get("items", [])
    shutil.move(claimed, paths.runs_done / claimed.name)
    if as_plan:
        plans.save(paths, claimed.stem, name, report, items, head)
    else:
        line = t("report.line", name=name, report=report)
        outbox.put(paths, line, reply_to=payload.get("reply_to"))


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
        os.environ[tg_bridge.KIND_ENV] = kind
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
        finish(
            paths,
            claimed,
            name,
            report,
            as_plan=as_plan,
            head=head,
        )
        ledger.set_status(paths, claimed.stem, "plan" if as_plan else outcome)
        runlog.record(
            paths,
            project=name,
            kind=kind,
            seconds=time.time() - started,
            outcome=outcome,
            usage=_take_usage(paths, claimed.stem),
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
