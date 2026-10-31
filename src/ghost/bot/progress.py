import asyncio
import contextlib

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 3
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


async def animate(
    bot: Bot, sent: Message, paths: StatePaths, key: str, label: str
) -> None:
    for tick in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL:
            done = t(
                "progress.final", label=label, status=t(f"status.{status}")
            ).strip()
            await _edit(bot, sent, done)
            return
        pool = frames("running" if status == "running" else "queued")
        await _edit(bot, sent, f"{pool[tick % len(pool)]}  {label}".strip())
        await asyncio.sleep(TICK_SECONDS)


def track(bot: Bot, sent: Message, paths: StatePaths, key: str, label: str) -> None:
    job = asyncio.create_task(animate(bot, sent, paths, key, label))
    _running.add(job)
    job.add_done_callback(_running.discard)
