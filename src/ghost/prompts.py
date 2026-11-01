"""Worker prompts: the template for the run kind, filled with project context."""

import json
from datetime import datetime
from pathlib import Path

from ghost import notes
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.reminders import TZ
from ghost.settings import ROOT, Settings

WORKERS = ROOT / "workers"
NOTES_LIMIT = 3000
PLAN_KINDS = frozenset({"team_batch"})
QUESTION_KINDS = frozenset({"question"})
TG_CMD = f"{Path.home()}/.local/share/ghost/venv/bin/python -m ghost.tg"
WAIT_CMD = f"{Path.home()}/.local/share/ghost/venv/bin/python -m ghost.waitctl"
PLAIN_FIELDS = {"source", "kind", "text", "reply_to", "project", "continued"}


def template_for(kind: str, *, resume: bool = False) -> str:
    if resume:
        return "resume.md"
    if kind in PLAN_KINDS:
        return "plan.md"
    return "question.md" if kind in QUESTION_KINDS else "prompt.md"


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
        input=_input_of(run_file),
        notes=notes.digest(text, NOTES_LIMIT),
        notes_file=notes_file,
        pending_dir=paths.pending,
        projects_file=settings.projects_file,
        tg_cmd=TG_CMD,
        wait_cmd=WAIT_CMD,
        now=datetime.now(TZ).strftime("%a %b %d %H:%M"),
    )


def _input_of(run_file: Path) -> str:
    """The run's input inline, so the model does not spend a turn reading it."""
    try:
        payload = json.loads(run_file.read_text())
    except (OSError, ValueError):
        return ""
    if set(payload) <= PLAIN_FIELDS:
        return str(payload.get("text", ""))
    return json.dumps(payload, ensure_ascii=False, indent=1)
