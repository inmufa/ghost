"""One run of a task: resume its session, wait for the result, hand it over."""

import fcntl
import json
import logging
import os
import sys
import time
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ghost import (
    accounts,
    briefing,
    chat,
    claude_cmd,
    control,
    files,
    gitinfo,
    hold,
    ledger,
    live,
    models,
    outbox,
    policy,
    prompts,
    pushes,
    refusals,
    runlog,
    saved,
    session,
    slots,
    tg_bridge,
    tokens,
    transcripts,
)
from ghost.finishing import finish, hand_back
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project, load_projects
from ghost.prompts import PLAN_KINDS
from ghost.reminders import TZ
from ghost.settings import Settings
from ghost.sharing import chats, gate

log = logging.getLogger(__name__)
NOT_WORK = "NOT_WORK"
ROUTER_MODEL = ("opus", "medium")
PLAN_EFFORT = "medium"
SLOT_POLL = 2.0


@dataclass(frozen=True)
class Job:
    settings: Settings
    paths: StatePaths
    claimed: Path
    payload: dict
    item: saved.Saved
    project: Project | None

    @property
    def kind(self) -> str:
        return self.payload.get("kind") or "owner"

    @property
    def is_router(self) -> bool:
        return self.item.slug == saved.GENERAL

    @property
    def is_plan(self) -> bool:
        return self.kind in PLAN_KINDS

    @property
    def account(self) -> str:
        return accounts.active(self.paths, self.settings.ACCOUNTS)

    @property
    def config_dir(self) -> Path:
        return self.settings.ACCOUNTS[self.account]

    @property
    def level(self) -> str:
        """The level asked for, else the one this task last worked at."""
        kept = chat.entry(self.paths, self.item.slug).get("level")
        return self.payload.get("level") or kept or "normal"


def make_job(settings: Settings, paths: StatePaths, claimed: Path) -> Job:
    payload = json.loads(claimed.read_text())
    name = payload.get("project") or saved.GENERAL
    project = load_projects(settings.projects_file).get(name)
    if name == saved.GENERAL:
        item = saved.router()
    else:
        if project:
            saved.ensure(paths, project)
        found = saved.get(paths, name)
        if found is None:
            msg = f"there is no task named {name}"
            raise ValueError(msg)
        item = found
    return Job(settings, paths, claimed, payload, item, project)


def engine(job: Job) -> tuple[str, str]:
    """(model, effort) of a run; the owner's own choice wins."""
    if job.is_plan:
        return models.PLAN_MODEL, PLAN_EFFORT
    own = models.of_task(job.paths, job.item.slug)
    if job.is_router:
        model, effort = ROUTER_MODEL
        return own or model, effort
    usage = accounts.active_usage(job.paths, job.settings.ACCOUNTS)
    model, effort = policy.pick(job.level, usage)
    model = own or models.chosen(job.paths) or model
    return model, models.effort(job.paths) or effort


def environment(job: Job) -> dict[str, str]:
    found = {
        **accounts.clean(
            tokens.worker_env(job.settings.TOKENS_DIR, job.item.slug),
        ),
        **accounts.env(job.config_dir),
        tg_bridge.KIND_ENV: job.kind,
        chats.TITLE: job.item.title,
        chats.STEP: str(job.paths.activity / job.claimed.stem),
        "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
    }
    found.pop(pushes.ENV, None)
    if job.payload.get("allow_push"):
        found[pushes.ENV] = "1"
    return found


def _run_settings(job: Job, *, is_bare: bool) -> dict:
    """What a run adds to the owner's settings; a bare run has no shared tools."""
    allow = refusals.rules(job.payload.get("allow") or [])
    return {
        **({} if is_bare else {"hooks": gate.hooks()}),
        **({"permissions": {"allow": allow}} if allow else {}),
    }


def _mode_flags(job: Job) -> list[str]:
    if job.is_router:
        return claude_cmd.router_flags([job.paths.attachments, job.paths.notes])
    allow_push = bool(job.payload.get("allow_push"))
    return claude_cmd.flags(plan_mode=job.is_plan, allow_push=allow_push)


def command_for(
    job: Job, session_id: str, engine_: tuple[str, str], *, resume: bool
) -> list[str]:
    sources = [
        job.config_dir.expanduser() / ".claude.json",
        claude_cmd.DEFAULT_JSON,
    ]
    bare = job.is_router or job.is_plan
    mcp_file = claude_cmd.connectors(
        job.settings.STATE_DIR, sources, () if bare else claude_cmd.MCP_KEEP
    )
    return claude_cmd.build(
        job.settings.CLAUDE_BIN,
        session=session_id,
        resume=resume,
        title=job.item.title,
        model=engine_[0],
        effort=engine_[1],
        rules=""
        if bare
        else prompts.rules(job.settings, job.paths, job.item, job.project),
        mcp_file=mcp_file,
        mode_flags=_mode_flags(job),
        settings=_run_settings(job, is_bare=bare),
    )


def execute(job: Job, prompt: str, session_id: str, *, resume: bool) -> session.Outcome:
    chosen = engine(job)
    out = session.run(
        command_for(job, session_id, chosen, resume=resume),
        prompt=prompt,
        cwd=job.item.repo,
        env=environment(job),
        paths=job.paths,
        key=job.claimed.stem,
        project=job.item.slug,
        live=job.kind == "owner" and not job.payload.get("compact"),
        activity_file=job.paths.activity / job.claimed.stem,
    )
    _save_context(
        job.paths.ctx_file, tokens=out.tokens, window=out.window, model=chosen[0]
    )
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


def _save_context(file: Path, **fields: int | str) -> None:
    try:
        data = json.loads(file.read_text())
    except (OSError, ValueError):
        data = {}
    data.update({key: value for key, value in fields.items() if value})
    files.write_json(file, data)


def claim(paths: StatePaths, run_file: Path, account: str = "") -> Path | None:
    held = hold.is_on(paths, account) and hold.is_team(run_file)
    if held or control.is_paused(paths):
        return None
    claimed = paths.runs_active / run_file.name
    try:
        run_file.rename(claimed)
    except FileNotFoundError:
        return None
    return claimed


def _plan(job: Job) -> tuple[str, str, dict]:
    prompt = prompts.plan(job.paths, job.claimed, job.item, job.project)
    out = execute(job, prompt, chat.new_id(), resume=False)
    return (*verdict(out), out.usage)


def _compact(job: Job, session_id: str) -> tuple[str, str, dict]:
    """Claude Code's own /compact, inside the same session."""
    before = chat.entry(job.paths, job.item.slug).get("tokens", 0)
    focus = str(job.payload.get("text", ""))
    out = execute(job, f"/compact {focus}".strip(), session_id, resume=True)
    report, outcome = verdict(out)
    if out.error or outcome not in {"ok", "empty"}:
        return report, "failed" if outcome == "empty" else outcome, out.usage
    return t("compact.done", project=job.item.title, before=before), "ok", out.usage


def _in_window(job: Job, session_id: str) -> tuple[str, str, dict]:
    """The session is open on the screen or in the Claude app: work goes in there."""
    slug = job.item.slug
    if job.payload.get("compact"):
        return t("live.compact"), "ok", {}
    asked = str(job.payload.get("text", ""))
    tail = transcripts.Tail(transcripts.find(job.config_dir, session_id))
    activity_file = job.paths.activity / job.claimed.stem

    def show_steps() -> None:
        for event in tail.events():
            session.log_steps(activity_file, event)

    out = live.run(
        job.paths,
        session_id,
        key=job.claimed.stem,
        project=slug,
        prompt=_informed(job, prompts.message(job.payload)),
        on_waiting=lambda: outbox.put(job.paths, t("live.waiting"), slot=slug),
        on_poll=show_steps,
    )
    if out.error and not out.text:
        return t("live.gone"), "failed", {}
    report, outcome = verdict(out)
    if outcome == "ok":
        kept = chat.entry(job.paths, slug).get("tokens", 0)
        chat.remember(job.paths, slug, tokens=kept, ask=asked, answer=report)
    return report, outcome, {}


def _hold(job: Job) -> None:
    """The limit stopped a team run: it goes back to wait with the others."""
    known = hold.is_on(job.paths, job.account)
    usage = accounts.active_usage(job.paths, job.settings.ACCOUNTS)
    until = hold.start(job.paths, job.account, usage)
    job.claimed.rename(job.paths.runs / job.claimed.name)
    job.paths.active_file.unlink(missing_ok=True)
    ledger.set_status(job.paths, job.claimed.stem, "queued")
    if known:
        return
    clock = datetime.fromtimestamp(until, TZ).strftime("%d %b %H:%M")
    outbox.put(job.paths, t("hold.on", until=clock))


def _informed(job: Job, prompt: str) -> str:
    """The main chat hears what goes on everywhere before the owner's words."""
    if not job.is_router or job.payload.get("compact"):
        return prompt
    try:
        news = briefing.text(job.settings, job.paths)
    except (OSError, ValueError, KeyError):
        log.exception("no briefing for the main chat")
        return prompt
    return f"{news}\n\n---\n\nThe owner's message:\n{prompt}"


def work(job: Job) -> tuple[str, str, dict]:
    if not job.is_router and not Path(job.item.repo).is_dir():
        return t("worker.no_folder", folder=job.item.repo), "failed", {}
    if job.is_plan:
        return _plan(job)
    slug, account = job.item.slug, job.account
    session_id = chat.session(job.paths, slug, account) or chat.begin(
        job.paths, slug, account
    )
    exists = transcripts.find(job.config_dir, session_id) is not None
    if exists and live.is_linked(job.paths, session_id):
        return _in_window(job, session_id)
    if exists and transcripts.open_window(
        job.settings.CLAUDE_BIN, environment(job), session_id
    ):
        return t("worker.open", slug=slug, key=job.claimed.stem), "failed", {}
    if job.payload.get("compact"):
        return _compact(job, session_id) if exists else (t("compact.none"), "ok", {})
    if exists:
        prompt = prompts.message(job.payload)
    else:
        seed = chat.seed(job.paths, slug)
        prompt = prompts.opening(job.paths, slug, job.payload, seed)
    out = execute(job, _informed(job, prompt), session_id, resume=exists)
    if not job.is_router:
        refusals.keep(job.paths, slug, out.denials)
    report, outcome = verdict(out)
    if outcome == "ok":
        chat.remember(
            job.paths,
            slug,
            tokens=out.tokens,
            ask=str(job.payload.get("text", "")),
            answer=report,
            level=job.level,
        )
    return report, outcome, out.usage


@contextmanager
def turn(job: Job) -> Iterator[bool]:
    """Wait for a free place among the parallel runs; False when stopped meanwhile."""
    if job.is_router:
        yield True
        return
    while not job.paths.interrupt_flag.exists():
        usage = accounts.active_usage(job.paths, job.settings.ACCOUNTS)
        for number in range(policy.parallel(usage)):
            with (job.paths.parallel / str(number)).open("w") as place:
                try:
                    fcntl.flock(place, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    continue
                yield True
                return
        time.sleep(SLOT_POLL)
    job.paths.interrupt_flag.unlink(missing_ok=True)
    yield False


def perform(job: Job) -> tuple[str, str, dict]:
    with turn(job) as free:
        if not free:
            return t("worker.stopped"), "cancelled", {}
        ledger.set_status(job.paths, job.claimed.stem, "running")
        return work(job)


def _settle(
    paths: StatePaths, claimed: Path, name: str, job: Job | None, result: tuple
) -> str:
    """Hand the result over; returns the final status."""
    report, outcome, _ = result
    as_plan = bool(job and job.is_plan and outcome == "ok")
    if as_plan and report.strip().startswith(NOT_WORK):
        report = report.strip().removeprefix(NOT_WORK).strip()
        if not report:
            as_plan, outcome = False, "skipped"
    if job and not job.is_plan and job.item.kind == "code":
        pushes.refresh(paths, job.item.slug, job.item.repo)
    head = gitinfo.head(job.item.repo) if job and as_plan else ""
    finish(paths, claimed, name, report, outcome=outcome, as_plan=as_plan, head=head)
    return "plan" if as_plan else outcome


def run(run_file: Path) -> None:
    settings = Settings()
    base = StatePaths(settings.STATE_DIR)
    base.ensure()
    paths = slots.scoped(base, slots.of_run(run_file))
    with paths.worker_lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        claimed = claim(paths, run_file, accounts.active(paths, settings.ACCOUNTS))
        if claimed is None:
            return
        paths.interrupt_flag.unlink(missing_ok=True)
        payload = json.loads(claimed.read_text())
        name = payload.get("project") or saved.GENERAL
        kind = payload.get("kind") or "owner"
        active = {
            "pid": os.getpid(),
            "project": name,
            "key": claimed.stem,
            "kind": kind,
        }
        files.write_json(paths.active_file, active)
        started = time.time()
        job = None
        try:
            job = make_job(settings, paths, claimed)
            result = perform(job)
        except Exception as error:  # noqa: BLE001 - the owner must hear about any crash
            traceback.print_exc()
            result = t("worker.failed", name=name, error=error), "crashed", {}
        finally:
            hand_back(paths)
        if job and job.is_plan and result[1] == "limit":
            _hold(job)
            return
        status = _settle(paths, claimed, name, job, result)
        ledger.set_status(paths, claimed.stem, status)
        runlog.record(
            paths,
            project=name,
            kind=kind,
            seconds=time.time() - started,
            outcome=result[1] if status != "skipped" else status,
            usage=result[2] or None,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
