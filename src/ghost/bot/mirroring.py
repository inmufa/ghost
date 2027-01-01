"""Shows the work typed into an open window in that session's topic, as it happens."""

import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass, field

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from ghost import activity, mirror, slots, talk, transcripts
from ghost.bot import layout, topics
from ghost.bot.delivery import send_report
from ghost.bot.formatting import esc
from ghost.bot.progress import render
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

log = logging.getLogger(__name__)
TICK_SECONDS = 3
ASK_LIMIT = 600


@dataclass
class Following:
    turn: str
    tail: transcripts.Tail
    started: float = field(default_factory=time.time)
    entries: list[dict] = field(default_factory=list)
    last: str = ""


_following: dict[str, Following] = {}


def _ask(turn: mirror.Turn) -> str:
    text = mirror.redact(turn.text.strip())
    text = text if len(text) <= ASK_LIMIT else text[: ASK_LIMIT - 1] + "…"
    return t("mirror.ask", text=esc(text)) if text else t("mirror.continues")


def _steps(follow: Following) -> str:
    for event in follow.tail.events():
        for entry in activity.entries_of(event):
            hidden = {k: mirror.redact(str(v)) for k, v in entry.items()}
            follow.entries.append(hidden)
    return render(follow.entries, time.time() - follow.started)


async def _edit(bot: Bot, chat_id: int, message: int, text: str) -> None:
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(text, chat_id=chat_id, message_id=message)


async def _finish(
    bot: Bot,
    chat_id: int,
    paths: StatePaths,
    slug: str,
    turn: mirror.Turn,
    shown: mirror.Shown,
) -> None:
    """The request stays without its steps, and the answer follows it."""
    note = {"aborted": t("mirror.stopped"), "answer": ""}.get(
        turn.reason, t("mirror.failed")
    )
    await _edit(
        bot, chat_id, shown.message, "\n".join(filter(None, (_ask(turn), note)))
    )
    for part in layout.parts(turn.answer.strip()) if turn.answer.strip() else []:
        sent = await send_report(bot, paths, chat_id, slug, part, silent=True)
        slots.link(paths, sent, slug)


async def follow(
    bot: Bot,
    settings: Settings,
    paths: StatePaths,
    slug: str,
    account: str,
    session: str,
) -> None:
    turn = mirror.turn_of(paths, session)
    shown = mirror.shown_of(paths, session)
    if turn is None or (shown and shown.turn == turn.id and shown.done):
        return
    if turn.from_ghost:
        # Work sent from Telegram has its own progress message and answer.
        if shown and shown.turn == turn.id:
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_message(settings.REPORT_CHAT_ID, shown.message)
        mirror.remember(paths, session, mirror.Shown(turn.id, done=True))
        return
    chat_id = settings.REPORT_CHAT_ID
    if shown is None or shown.turn != turn.id:
        file = transcripts.find(settings.ACCOUNTS[account], session)
        sent = await topics.post(
            bot, paths, chat_id, slug, _ask(turn), disable_notification=True
        )
        slots.link(paths, sent.message_id, slug)
        size = file.stat().st_size if file else 0
        shown = mirror.Shown(turn.id, sent.message_id, size)
        mirror.remember(paths, session, shown)
    if turn.done:
        _following.pop(session, None)
        shown.done = True
        mirror.remember(paths, session, shown)
        await _finish(bot, chat_id, paths, slug, turn, shown)
        return
    state = _following.get(session)
    if state is None or state.turn != turn.id:
        file = transcripts.find(settings.ACCOUNTS[account], session)
        if file is None:
            return
        state = Following(turn.id, transcripts.Tail(file, shown.offset))
        _following[session] = state
    text = f"{_ask(turn)}\n{_steps(state)}"
    if text != state.last:
        state.last = text
        await _edit(bot, chat_id, shown.message, text)


def note(paths: StatePaths, slug: str, session: str) -> None:
    """The same turns, only written into the chat of the app."""
    turn, shown = mirror.turn_of(paths, session), mirror.shown_of(paths, session)
    is_known = shown is not None and shown.turn == turn.id if turn else True
    if turn is None or (is_known and shown.done):
        return
    if not turn.from_ghost and not is_known:
        talk.add(paths, slug, "me", mirror.redact(turn.text.strip()))
    if turn.done and not turn.from_ghost:
        talk.add(paths, slug, "ghost", turn.answer.strip())
    is_over = turn.done or turn.from_ghost
    mirror.remember(paths, session, mirror.Shown(turn.id, done=is_over))


async def mirror_loop(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    while True:
        for slug, account, session in mirror.linked_tasks(paths):
            if not settings.has_chat:
                note(paths, slug, session)
                continue
            if account not in settings.ACCOUNTS or not topics.of(paths, slug):
                continue
            try:
                await follow(bot, settings, paths, slug, account, session)
            except TelegramAPIError as error:
                log.warning("window of %s was not shown: %s", slug, error)
        await asyncio.sleep(TICK_SECONDS)
