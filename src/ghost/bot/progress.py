import asyncio
import contextlib
import json
from collections.abc import Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger
from ghost.bot.limitline import footer
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 1
DOT_CYCLE = 4
MAX_TICKS = 3600
THINKING = "thinking"
FINAL = {"ok", "plan", "timeout", "empty", "crashed", "cancelled"}
_running: set[asyncio.Task] = set()


def tag(label: str) -> str:
    return t("project.tag", project=label) if label else ""


async def _edit(bot: Bot, sent: Message, text: str) -> None:
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text, chat_id=sent.chat.id, message_id=sent.message_id
        )


def frame(word: str, tick: int) -> str:
    return f"{word}{'.' * (tick % DOT_CYCLE)}"


def activity_of(paths: StatePaths, key: str) -> str:
    file = paths.activity / key
    text = file.read_text().strip() if file.exists() else ""
    return text or THINKING


def orphaned(paths: StatePaths, key: str) -> bool:
    file = paths.active_file
    active = json.loads(file.read_text()) if file.exists() else {}
    return active.get("key") != key


async def animate(
    bot: Bot,
    sent: Message,
    paths: StatePaths,
    key: str,
    extra: Sequence[tuple[int, int]] = (),
) -> None:
    queued = t("progress.queued")
    for tick in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL or (status == "running" and orphaned(paths, key)):
            doomed = [(sent.chat.id, sent.message_id), *extra]
            for chat_id, message_id in doomed:
                with contextlib.suppress(TelegramAPIError):
                    await bot.delete_message(chat_id, message_id)
            return
        word = activity_of(paths, key) if status == "running" else queued
        await _edit(bot, sent, frame(word, tick) + footer())
        await asyncio.sleep(TICK_SECONDS)


def track(
    bot: Bot,
    sent: Message,
    paths: StatePaths,
    key: str,
    extra: Sequence[tuple[int, int]] = (),
) -> None:
    job = asyncio.create_task(animate(bot, sent, paths, key, extra))
    _running.add(job)
    job.add_done_callback(_running.discard)
