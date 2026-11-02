import fcntl
import json
import os
import shutil
import sys
import time
from pathlib import Path

from ghost import (
    accounts,
    chat,
    claude_cmd,
    control,
    followups,
    inbox,
    ledger,
    models,
    outbox,
    plans,
    runlog,
    session,
    tg_bridge,
    tokens,
    worktree,
)
from ghost.claude_cmd import flags
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.prompts import (
    PLAN_KINDS,
    QUESTION_KINDS,
    _input_of,
    build_prompt,
    template_for,
)
from ghost.settings import Settings

__all__ = [
    "PLAN_KINDS",
    "QUESTION_KINDS",
    "_input_of",
    "build_prompt",
    "flags",
    "template_for",
]

QUESTION_MODEL = "haiku"
TRACKED_KINDS = frozenset({"owner", "approved_plan"})
NOT_WORK = "NOT_WORK"
CHARS_PER_TOKEN = 4
SEED_HEAD = "Earlier in this conversation (digest):"
CONTINUE_NOTE = (
    "The previous Claude account hit its usage limit during this task. Check what "
    "was already done (git status/log, MRs, sent messages) before repeating anything."
)
COMPACT_PROMPT = (
    "Compact this conversation. Write a dense summary that a fresh session can "
    "continue from: owner decisions and standing orders, open tasks with state "
    "and links, branches/MRs, pending questions, key facts. No pleasantries. "
    "Do not run tools or change anything. Owner note: {focus}"
)


def repo_of(settings: Settings, name: str) -> str:
    project = load_projects(settings.projects_file).get(name)
    if project:
        return project.repo
    home = settings.STATE_DIR / "general"
    home.mkdir(parents=True, exist_ok=True)
    return str(home)


def model_for(settings: Settings, paths: StatePaths, kind: str) -> str:
    if kind in QUESTION_KINDS:
        return QUESTION_MODEL
    if kind in PLAN_KINDS:
        return models.PLAN_MODEL
    return models.active(paths, settings.WORKER_MODEL)


def execute(  # noqa: PLR0913
    settings: Settings,
    paths: StatePaths,
    prompt: str,
    repo: str,
    *,
    kind: str,
    project: str,
    key: str,
    resume: str = "",
) -> session.Outcome:
    account = accounts.active(paths, settings.ACCOUNTS)
    command = claude_cmd.build(
        settings.CLAUDE_BIN,
        settings.STATE_DIR,
        read_only=kind in PLAN_KINDS | QUESTION_KINDS,
        model=model_for(settings, paths, kind),
        effort="" if kind in QUESTION_KINDS else models.effort(paths),
        resume=resume,
    )
    env = {
        **tokens.worker_env(settings.TOKENS_DIR, project),
        **accounts.env(settings.ACCOUNTS[account]),
        "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
    }
    out = session.run(
        command,
        prompt=prompt,
        cwd=repo,
        env=env,
        paths=paths,
        key=key,
        project=project,
        live=kind == "owner",
        activity_file=paths.activity / key,
    )
    _save_context(paths.ctx_file, tokens=out.tokens, window=out.window)
    return out


def verdict(out: session.Outcome) -> tuple[str, str]:
    if out.timed_out:
        return t("worker.timeout"), "timeout"
    if out.interrupted:
        return t("worker.stopped"), "cancelled"
    if accounts.is_limit(out.text, error=out.error):
        return out.text, "limit"
    if not out.text.strip():
        return t("worker.empty"), "empty"
    return out.text, "failed" if out.error else "ok"


def _save_context(file: Path, **fields: int) -> None:
    try:
        data = json.loads(file.read_text())
    except (OSError, ValueError):
        data = {}
    data.update({key: value for key, value in fields.items() if value})
    file.write_text(json.dumps(data))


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
) -> tuple[str, str, dict]:
    project = load_projects(settings.projects_file).get(name)
    base = repo_of(settings, name)
    isolated = bool(project and project.worktree and kind not in QUESTION_KINDS)
    payload = json.loads(claimed.read_text())
    with worktree.checkout(
        base, paths.worktrees / claimed.stem, enabled=isolated
    ) as repo:
        threaded = kind == "owner" or kind in QUESTION_KINDS
        account = accounts.active(paths, settings.ACCOUNTS)
        sid = chat.session(paths, name, account) if threaded else ""
        common = {"kind": kind, "project": name, "key": claimed.stem}
        if payload.get("compact"):
            return compact(settings, paths, name, sid, repo, common, payload)
        out = None
        if sid:
            prompt = build_prompt(
                settings, paths, claimed, name, kind=kind, repo=repo, resume=True
            )
            out = execute(settings, paths, prompt, repo, resume=sid, **common)
            if out.error and not out.interrupted and verdict(out)[1] != "limit":
                out = None
        if out is None:
            prompt = build_prompt(settings, paths, claimed, name, kind=kind, repo=repo)
            seed = chat.seed(paths, name) if threaded else ""
            if seed:
                prompt = f"{SEED_HEAD}\n{seed}\n\n{prompt}"
            if payload.get("continued"):
                prompt = f"{CONTINUE_NOTE}\n\n{prompt}"
            out = execute(settings, paths, prompt, repo, **common)
        report, outcome = verdict(out)
        if threaded and outcome == "ok":
            chat.remember(
                paths,
                name,
                session_id=out.session,
                account=account,
                tokens=out.tokens,
                ask=str(payload.get("text", "")),
                answer=report,
            )
        return report, outcome, out.usage


def compact(  # noqa: PLR0913, PLR0917
    settings: Settings,
    paths: StatePaths,
    name: str,
    sid: str,
    repo: str,
    common: dict,
    payload: dict,
) -> tuple[str, str, dict]:
    """Summarise a warm thread, then continue from that summary only."""
    if not sid:
        return t("compact.cold"), "ok", {}
    prompt = COMPACT_PROMPT.format(focus=payload.get("text", ""))
    out = execute(settings, paths, prompt, repo, resume=sid, **common)
    report, outcome = verdict(out)
    if outcome != "ok":
        return report, outcome, out.usage
    chat.compacted(paths, name, report.strip())
    after = len(report) // CHARS_PER_TOKEN
    done = t("compact.done", project=name, before=out.tokens, after=after)
    return done, outcome, out.usage


def finish(  # noqa: PLR0913
    paths: StatePaths,
    claimed: Path,
    name: str,
    report: str,
    *,
    outcome: str,
    as_plan: bool,
    head: str = "",
) -> None:
    paths.active_file.unlink(missing_ok=True)
    payload = json.loads(claimed.read_text())
    shutil.move(claimed, paths.runs_done / claimed.name)
    if as_plan:
        plans.save(paths, claimed.stem, name, report, payload.get("items", []), head)
    elif outcome == "limit":
        hit = {"key": claimed.stem, "project": name, "text": report}
        (paths.limited / f"{claimed.stem}.json").write_text(json.dumps(hit))
    elif outcome != "skipped":
        line = t("report.line", name=name, report=report)
        outbox.put(paths, line, reply_to=payload.get("reply_to"))
    if outcome == "ok" and payload.get("kind", "owner") in TRACKED_KINDS:
        ask = str(payload.get("text") or payload.get("plan") or "")
        followups.track(paths, claimed.stem, name, ask, report)


def hand_back(paths: StatePaths) -> None:
    """Messages that reached the inbox after the session closed go back on the stack."""
    for entry in inbox.close_live(paths):
        control.stack(paths, entry)


def run(run_file: Path) -> None:
    settings = Settings()
    paths = StatePaths(settings.STATE_DIR)
    paths.ensure()
    with paths.worker_lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        claimed = claim(paths, run_file)
        if claimed is None:
            return
        paths.interrupt_flag.unlink(missing_ok=True)
        payload = json.loads(claimed.read_text())
        name = payload.get("project") or "general"
        kind = payload.get("kind") or "owner"
        os.environ[tg_bridge.KIND_ENV] = kind
        active = {
            "pid": os.getpid(),
            "project": name,
            "key": claimed.stem,
            "kind": kind,
        }
        paths.active_file.write_text(json.dumps(active))
        ledger.set_status(paths, claimed.stem, "running")
        started = time.time()
        usage = None
        try:
            report, outcome, usage = work(settings, paths, claimed, name, kind=kind)
        except (OSError, KeyError, ValueError) as error:
            report, outcome = t("worker.failed", name=name, error=error), "crashed"
        finally:
            hand_back(paths)
        as_plan = kind in PLAN_KINDS and outcome == "ok"
        if as_plan and report.strip() == NOT_WORK:
            as_plan, outcome = False, "skipped"
        head = worktree.head(repo_of(settings, name))
        finish(
            paths, claimed, name, report, outcome=outcome, as_plan=as_plan, head=head
        )
        ledger.set_status(paths, claimed.stem, "plan" if as_plan else outcome)
        runlog.record(
            paths,
            project=name,
            kind=kind,
            seconds=time.time() - started,
            outcome=outcome,
            usage=usage or None,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
