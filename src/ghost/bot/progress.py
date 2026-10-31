import asyncio
import contextlib
import json

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 1
WORD_TICKS = 10
DOT_CYCLE = 4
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


def frame(word: str, tick: int, stage: str = "") -> str:
    return f"{stage}{word}{'.' * (tick % DOT_CYCLE)}"


def stage_of(paths: StatePaths, key: str, total: int) -> int:
    file = paths.stages / key
    digit = file.read_text().strip() if file.exists() else ""
    return min(int(digit), total) if digit.isdigit() and int(digit) else 1


def orphaned(paths: StatePaths, key: str) -> bool:
    file = paths.active_file
    active = json.loads(file.read_text()) if file.exists() else {}
    return active.get("key") != key


async def animate(bot: Bot, sent: Message, paths: StatePaths, key: str) -> None:
    for tick in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL or (status == "running" and orphaned(paths, key)):
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_message(sent.chat.id, sent.message_id)
            return
        if status == "running":
            pool = frames("running")
            number = stage_of(paths, key, len(pool))
            label = f"[{number}/{len(pool)}] "
            word = pool[number - 1]
        else:
            label, word = "[0/4] ", frames("queued")[0]
        await _edit(bot, sent, frame(word, tick, label))
        await asyncio.sleep(TICK_SECONDS)


def track(bot: Bot, sent: Message, paths: StatePaths, key: str) -> None:
    job = asyncio.create_task(animate(bot, sent, paths, key))
    _running.add(job)
    job.add_done_callback(_running.discard)
