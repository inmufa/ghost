"""The owner's answer to something that waited for them.

Everything here runs without a pause between the check and the change, so a tap in
Telegram at the same moment cannot settle the same thing twice.
"""

from collections.abc import Callable
from typing import NamedTuple

from aiohttp import web

from ghost import (
    accounts,
    decisions,
    files,
    offers,
    pending,
    pushes,
    refusals,
    runner,
    suggestions,
    talk,
)
from ghost.app.access import devices
from ghost.app.context import CONTEXT, Context, body_of, text_of
from ghost.app.errors import GONE, INVALID, AppError
from ghost.app.view import needs
from ghost.app.view.live import HUB
from ghost.app.view.tasks import slot_of
from ghost.locales import t

routes = web.RouteTableDef()
MAX_ID = 200
# The longest message Telegram takes, so the longest draft fits.
MAX_ANSWER = 4096
# A yes with this word asks to talk the plan over before anything runs.
DISCUSS = "discuss"


class Answer(NamedTuple):
    is_yes: bool
    text: str


def _launch(context: Context, need: dict, payload: dict | None) -> None:
    """Start the approved work and write the yes into the task's chat."""
    if payload is None:
        raise AppError(GONE)
    slot = slot_of(need["task"])
    said = t(
        f"app.said.{need['kind']}",
        title=need["title"],
        details=need.get("details", ""),
    )
    talk.add(context.paths, slot, "me", said)
    runner.launch(context.paths, payload, needs.key_of(need))


def _question(context: Context, need: dict, answer: Answer) -> None:
    if not answer.text:
        raise AppError(INVALID)
    done = decisions.answer(context.paths, needs.key_of(need), answer.text)
    if done.run is None:
        raise AppError(GONE)


def _offer_key(need: dict, folder_items: list[dict]) -> str:
    task = needs.key_of(need)
    return next((one["key"] for one in folder_items if one["task"] == task), "")


def _suggestion(context: Context, need: dict, answer: Answer) -> None:
    paths = context.paths
    key = _offer_key(need, offers.waiting(paths.suggested))
    payload = suggestions.take(paths, needs.key_of(need), key) if key else None
    if payload is None or answer.is_yes:
        _launch(context, need, payload)


def _allow(context: Context, need: dict, answer: Answer) -> None:
    paths, task = context.paths, needs.key_of(need)
    key = _offer_key(need, offers.waiting(paths.refused))
    if not key:
        raise AppError(GONE)
    if answer.is_yes:
        _launch(context, need, refusals.approve(paths, task, key))
    else:
        offers.take(paths.refused, task, key)


def _push(context: Context, need: dict, answer: Answer) -> None:
    slug = needs.key_of(need)
    if answer.is_yes:
        _launch(context, need, pushes.approve(context.paths, slug))
    else:
        pushes.forget(context.paths, slug)


def _draft(context: Context, need: dict, answer: Answer) -> None:
    """Only the exact words the owner saw, or wrote, may leave."""
    paths, key = context.paths, needs.key_of(need)
    if not answer.is_yes:
        is_done = pending.cancel(paths, key)
    elif not answer.text:
        raise AppError(INVALID)
    else:
        if answer.text != need["text"]:
            files.write(paths.pending / f"{key}.txt", answer.text)
        pending.mark_announced(paths, key, answer.text)
        is_done = pending.approve(paths, key)
    if not is_done:
        raise AppError(GONE)


def _said(context: Context, need: dict, who: str, key: str) -> None:
    talk.add(context.paths, slot_of(need["task"]), who, t(key))


def _plan(context: Context, need: dict, answer: Answer) -> None:
    paths, key = context.paths, needs.key_of(need)
    if not answer.is_yes:
        done = decisions.skip_plan(paths, key)
    elif answer.text == DISCUSS:
        done = decisions.discuss_plan(paths, key)
    else:
        done = decisions.start_plan(paths, context.registry.get(), key, allow_push=True)
    if done.said == "approval.handled":
        raise AppError(GONE)
    _said(context, need, "ghost", done.said)


def _followup(context: Context, need: dict, answer: Answer) -> None:
    paths, name = context.paths, needs.key_of(need)
    decide = decisions.continue_followup if answer.is_yes else decisions.ignore_followup
    done = decide(paths, name)
    if done.said == "followup.gone":
        raise AppError(GONE)
    _said(context, need, "ghost", done.said)


def _limit(context: Context, need: dict, answer: Answer) -> None:
    """A yes runs it again, on the account named in `text` if one is."""
    paths, key = context.paths, needs.key_of(need)
    if not answer.is_yes:
        (paths.limited / f"{key}.json").unlink(missing_ok=True)
        return
    if answer.text:
        if answer.text not in need["options"]:
            raise AppError(INVALID)
        accounts.choose(paths, answer.text)
    if decisions.retry_limited(paths, key) is None:
        raise AppError(GONE)


def _device(context: Context, need: dict, answer: Answer) -> None:
    knock = needs.key_of(need)
    if not devices.settle(context.paths, knock, is_allowed=answer.is_yes):
        raise AppError(GONE)


SETTLE: dict[str, Callable[[Context, dict, Answer], None]] = {
    "question": _question,
    "suggestion": _suggestion,
    "allow": _allow,
    "push": _push,
    "draft": _draft,
    "device": _device,
    "plan": _plan,
    "followup": _followup,
    "limit": _limit,
}


@routes.post("/api/needs/settle")
async def settle(request: web.Request) -> web.Response:
    context, body = request.app[CONTEXT], await body_of(request)
    need_id, is_yes = text_of(body, "id", MAX_ID), body.get("is_yes")
    text = text_of(body, "text", MAX_ANSWER, needed=False).strip()
    if not isinstance(is_yes, bool):
        raise AppError(INVALID)
    known = context.settings.ACCOUNTS
    need = needs.find(context.paths, context.settings.projects_file, need_id, known)
    if need is None:
        raise AppError(GONE)
    SETTLE[need["kind"]](context, need, Answer(is_yes=is_yes, text=text))
    await request.app[HUB].look()
    return web.Response(status=204)
