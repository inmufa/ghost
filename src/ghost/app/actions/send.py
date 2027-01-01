"""Talking to a task: text with files, a voice message, and stop."""

import tempfile
import time
from pathlib import Path

from aiohttp import web

from ghost import control, inbox, intent, saved, slots, talk
from ghost.app.actions.uploads import attached, receive
from ghost.app.context import CONTEXT, Context, body_of, text_of
from ghost.app.errors import (
    INVALID,
    NO_MEMORY,
    NO_SPEECH,
    NOT_HEARD,
    TOO_LONG,
    AppError,
)
from ghost.app.view.live import HUB
from ghost.app.view.messages import task_of
from ghost.asr.client import LowMemoryError, NoSpeechError, transcribe
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sending import busy, start_stack

routes = web.RouteTableDef()
MAX_TEXT = 20_000
MAX_VOICE = 5 * 1024 * 1024
VOICE = "Voice message"


def deliver(context: Context, slot: str, text: str) -> None:
    """Into the running session when it listens, else next in line."""
    now = time.time()
    entry = {
        "text": control.stamp(text, now),
        "project": slots.project_of(slot),
        "kind": "owner",
        "allow_push": intent.asks_push(text),
        "chat_id": context.settings.REPORT_CHAT_ID,
        "reply_to": None,
        "heard": None,
    }
    sp = slots.scoped(context.paths, slot)
    if inbox.offer(sp, entry):
        return
    control.stack(sp, entry)
    if not busy(sp):
        start_stack(sp)


@routes.post("/api/tasks/{task}/send")
async def send(request: web.Request) -> web.Response:
    context, slot, body = request.app[CONTEXT], task_of(request), await body_of(request)
    text = text_of(body, "text", MAX_TEXT, needed=False).strip()
    lines, names = attached(context, body.get("files", []))
    if not text and not names:
        raise AppError(INVALID)
    talk.add(context.paths, slot, "me", text, files=names)
    deliver(context, slot, "\n".join([text, *lines]).strip())
    await request.app[HUB].look()
    return web.Response(status=204)


async def _heard(request: web.Request) -> str:
    context = request.app[CONTEXT]
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "note"
        await receive(request, target, MAX_VOICE, TOO_LONG)
        async with context.voice_turn:
            try:
                return await transcribe(context.settings, target, "auto")
            except NoSpeechError as error:
                raise AppError(NO_SPEECH) from error
            except LowMemoryError as error:
                raise AppError(NO_MEMORY) from error


@routes.post("/api/tasks/{task}/voice")
async def voice(request: web.Request) -> web.Response:
    task_of(request)
    heard = await _heard(request)
    if not heard:
        raise AppError(NOT_HEARD)
    context, slot = request.app[CONTEXT], task_of(request)
    talk.add(context.paths, slot, "me", heard, files=[VOICE])
    deliver(context, slot, t("voice.caution", text=heard))
    await request.app[HUB].look()
    return web.Response(status=204)


def halt(paths: StatePaths, slot: str) -> None:
    """Stop the task, and its run for the team, after the step they are on."""
    known = slots.names(paths)
    for name in (slot, slot + saved.TEAM_SUFFIX):
        if name in known:
            control.stop(slots.scoped(paths, name))


@routes.post("/api/tasks/{task}/stop")
async def stop(request: web.Request) -> web.Response:
    halt(request.app[CONTEXT].paths, task_of(request))
    await request.app[HUB].look()
    return web.Response(status=204)
