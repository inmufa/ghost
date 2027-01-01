"""What a session is told: standing rules per task, and the message for one run."""

import json
from pathlib import Path

from ghost import notes
from ghost.paths import StatePaths
from ghost.projects import Project
from ghost.saved import Saved
from ghost.settings import ROOT, Settings

WORKERS = ROOT / "workers"
RULES = WORKERS / "rules"
NOTES_LIMIT = 3000
PLAN_KINDS = frozenset({"team_batch"})
PYTHON = Path.home() / ".local/share/ghost/venv/bin/python"
TG_CMD = f"{PYTHON} -m ghost.tg"
WAIT_CMD = f"{PYTHON} -m ghost.waitctl"
PLAIN_FIELDS = {
    "source",
    "kind",
    "text",
    "reply_to",
    "project",
    "continued",
    "level",
    "allow_push",
    "allow",
}
PUSH_NOTE = "[Pushing is approved for this request.]"
PLAN_NOTE = (
    "The owner approved the plan below. Do exactly that; if reality differs "
    "materially, stop and report."
)
SEED_HEAD = "Earlier in this task (digest of the previous session):"
CONTINUE_NOTE = (
    "The previous Claude account hit its usage limit during this task. Check what "
    "was already done (git status/log, MRs, sent messages) before repeating anything."
)


def orders_text(orders: tuple[dict, ...]) -> str:
    return "\n".join(
        "- " + "; ".join(f"{key}: {value}" for key, value in order.items())
        for order in orders
    )


def _notes_file(paths: StatePaths, slug: str) -> Path:
    return paths.notes / f"{slug}.md"


def _notes(paths: StatePaths, slug: str) -> str:
    file = _notes_file(paths, slug)
    return notes.digest(file.read_text(), NOTES_LIMIT) if file.exists() else ""


def rules(
    settings: Settings, paths: StatePaths, item: Saved, project: Project | None
) -> str:
    """Standing rules; they stay the same between runs so the prompt cache holds."""
    names = ["common", item.kind, *(["project"] if project else [])]
    text = "\n".join((RULES / f"{name}.md").read_text() for name in names)
    return text.format(
        title=item.title,
        slug=item.slug,
        repo=item.repo,
        questions_dir=paths.questions,
        notes_file=_notes_file(paths, item.slug),
        wait_cmd=WAIT_CMD,
        tg_cmd=TG_CMD,
        policy=project.policy if project else "",
        orders=(orders_text(project.orders) if project else "") or "none",
        health=(project.health_url if project else "") or "none",
        tier=project.reply_tier if project else "draft",
        pending_dir=paths.pending,
        auto_dir=paths.auto,
        projects_file=settings.projects_file,
        tasks_file=ROOT / "config" / "tasks.json",
    )


def input_of(payload: dict) -> str:
    """The run's input as plain text, or as JSON when it carries more than text."""
    if set(payload) <= PLAIN_FIELDS:
        return str(payload.get("text", ""))
    return json.dumps(payload, ensure_ascii=False, indent=1)


def message(payload: dict, seed: str = "") -> str:
    """The message for an owner run; a seed only opens a new session."""
    parts = [input_of(payload)]
    if payload.get("kind") == "approved_plan":
        parts.insert(0, PLAN_NOTE)
    if payload.get("allow_push"):
        parts.append(PUSH_NOTE)
    if payload.get("continued"):
        parts.insert(0, CONTINUE_NOTE)
    if seed:
        parts.insert(0, f"{SEED_HEAD}\n{seed}")
    return "\n\n".join(parts)


def opening(paths: StatePaths, slug: str, payload: dict, seed: str) -> str:
    """The first message of a session: the input plus what earlier sessions left."""
    text = message(payload, seed)
    kept = _notes(paths, slug)
    return f"Notes from earlier work, verify first:\n{kept}\n\n{text}" if kept else text


def plan(
    paths: StatePaths, run_file: Path, item: Saved, project: Project | None
) -> str:
    """Plan-only prompt for messages written by the team."""
    return (
        (WORKERS / "plan.md")
        .read_text()
        .format(
            project=item.slug,
            repo=item.repo,
            input_file=run_file,
            input=input_of(json.loads(run_file.read_text())),
            policy=project.policy if project else "",
            orders=orders_text(project.orders) if project else "",
            notes=_notes(paths, item.slug),
        )
    )
