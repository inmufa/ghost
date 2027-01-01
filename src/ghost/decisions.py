"""What the owner decides about things that wait, the same for the bot, app and chat."""

import json
from pathlib import Path
from typing import NamedTuple

from ghost import followups, gitinfo, plans, questions, runner, slots, talk
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project
from ghost.watcher import notice


class Done(NamedTuple):
    """`said` is the key of the text for the owner; `run` is the work it started."""

    said: str
    project: str | None = None
    run: Path | None = None


def start_plan(
    paths: StatePaths, projects: dict[str, Project], key: str, *, allow_push: bool
) -> Done:
    plan = plans.take(paths, key, approved=True)
    if plan is None:
        return Done("approval.handled")
    if not plans.is_untouched(plan):
        return Done("plan.tampered", plan.project)
    project = projects.get(plan.project)
    if plan.head and project and gitinfo.head(project.repo) != plan.head:
        return Done("plan.stale", plan.project)
    payload = {"kind": "approved_plan", "items": plan.items, "plan": plan.text}
    if allow_push:
        payload["allow_push"] = True
    run = runner.launch(paths, payload, plan.project)
    return Done("plan.started", plan.project, run)


def skip_plan(paths: StatePaths, key: str) -> Done:
    plan = plans.take(paths, key, approved=False)
    return Done("plan.skipped" if plan else "approval.handled")


def discuss_plan(paths: StatePaths, key: str) -> Done:
    plan = plans.peek(paths, key)
    if plan is None:
        return Done("approval.handled")
    lines = notice.lines(plan.items)
    text = t("plan.discuss", project=plan.project, lines=lines, plan=plan.text)
    payload = {"source": "bot", "kind": "owner", "text": text}
    run = runner.launch(paths, payload, plan.project)
    return Done("plan.discussing", plan.project, run)


def continue_followup(paths: StatePaths, name: str) -> Done:
    """Give the team's new messages to the task they belong to."""
    data = followups.take(paths, name)
    if data is None:
        return Done("followup.gone")
    text = followups.continue_text(data)
    payload = {"source": "bot", "kind": "owner", "text": text}
    run = runner.launch(paths, payload, data["project"])
    return Done("followup.continued", data["project"], run)


def ignore_followup(paths: StatePaths, name: str) -> Done:
    gone = followups.take(paths, name) is None
    return Done("followup.gone" if gone else "followup.ignored")


def retry_limited(paths: StatePaths, key: str) -> Path | None:
    """Run again what the usage limit stopped; the thread digest carries its context."""
    hit = paths.limited / f"{key}.json"
    done = paths.runs_done / f"{key}.json"
    if not hit.exists() or not done.exists():
        return None
    payload = {**json.loads(done.read_text()), "continued": True}
    hit.unlink(missing_ok=True)
    return runner.launch(paths, payload, payload.get("project"))


def answer(paths: StatePaths, key: str, text: str) -> Done:
    question = questions.close(paths, key)
    if question is None:
        return Done("approval.handled")
    slot = slots.name_of(question.project)
    talk.add(paths, slot, "ghost", question.text)
    talk.add(paths, slot, "me", text)
    ask = t("ask.followup", question=question.text, answer=text)
    run = runner.launch(paths, {"source": "bot", "text": ask}, question.project)
    return Done("ask.passed", question.project, run)
