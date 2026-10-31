import asyncio
import contextlib

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 1
WORD_TICKS = 10
DOT_CYCLE = 4
MARKS = "***+"
MAX_TICKS = 3600
FINAL = {"ok", "plan", "timeout", "empty", "crashed", "cancelled"}
_running: set[asyncio.Task] = set()


def tag(label: str) -> str:
    return t("project.tag", project=label) if label else ""


def frames(state: str) -> list[str]:
    return t(f"progress.{state}").split("|")


async def _edit(bot: Bot, sent: Message, text: str) -> None:
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text, chat_id=sent.chat.id, message_id=sent.message_id
        )


def frame(word: str, tick: int, mark: str = "*") -> str:
    return f"<code>[{mark}] {word}{'.' * (tick % DOT_CYCLE)}</code>"


async def animate(bot: Bot, sent: Message, paths: StatePaths, key: str) -> None:
    for tick in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL:
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_message(sent.chat.id, sent.message_id)
            return
        pool = frames("running" if status == "running" else "queued")
        word = pool[tick // WORD_TICKS % len(pool)]
        mark = MARKS[tick // WORD_TICKS % len(MARKS)] if status == "running" else "-"
        await _edit(bot, sent, frame(word, tick, mark))
        await asyncio.sleep(TICK_SECONDS)


def track(bot: Bot, sent: Message, paths: StatePaths, key: str) -> None:
    job = asyncio.create_task(animate(bot, sent, paths, key))
    _running.add(job)
    job.add_done_callback(_running.discard)
