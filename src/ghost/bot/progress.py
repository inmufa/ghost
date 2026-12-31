import asyncio
import contextlib
import json
from collections.abc import Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger, slots
from ghost.bot.formatting import esc, to_html
from ghost.bot.limitline import footer
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 3
MAX_TICKS = 3600
MESSAGE_LIMIT = 600
THINKING = "thinking"
FINAL = {
    "ok",
    "plan",
    "skipped",
    "timeout",
    "empty",
    "crashed",
    "cancelled",
    "limit",
    "failed",
}
_running: set[asyncio.Task] = set()


def tag(label: str) -> str:
    return t("project.tag", project=label) if label else ""


async def _edit(bot: Bot, sent: Message, text: str) -> None:
    with contextlib.suppress(TelegramAPIError):
        await bot.edit_message_text(
            text, chat_id=sent.chat.id, message_id=sent.message_id
        )


def activity_of(paths: StatePaths, key: str) -> str:
    file = paths.activity / key
    text = file.read_text().strip() if file.exists() else ""
    return text or THINKING


def read_log(paths: StatePaths, key: str, seen: int) -> list[dict]:
    """Stream-log entries of a run past the first `seen`."""
    file = paths.activity / f"{key}.log"
    try:
        lines = file.read_text().splitlines()
    except OSError:
        return []
    entries = []
    for line in lines[seen:]:
        try:
            entries.append(json.loads(line))
        except ValueError:
            entries.append({})
    return entries


def render(entry: dict) -> str:
    """Telegram HTML for a stream entry; empty when there is nothing to show."""
    text = str(entry.get("text", ""))
    if entry.get("kind") == "text":
        return to_html(text[:MESSAGE_LIMIT])
    if entry.get("kind") != "tool":
        return ""
    detail = str(entry.get("detail", ""))
    tail = f"\n<code>{esc(detail)}</code>" if detail else ""
    return f"▸ {esc(text)}{tail}"


def latest(entries: list[dict]) -> str:
    """The newest step worth showing."""
    return next((body for e in reversed(entries) if (body := render(e))), "")


def orphaned(paths: StatePaths, key: str) -> bool:
    return all(run.get("key") != key for run in slots.running(paths).values())


async def animate(
    bot: Bot,
    sent: Message,
    paths: StatePaths,
    key: str,
    extra: Sequence[tuple[int, int]] = (),
) -> None:
    """One message that follows the run and disappears when the report arrives."""
    seen, step, last = 0, "", ""
    for _ in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL or (status == "running" and orphaned(paths, key)):
            (paths.activity / f"{key}.log").unlink(missing_ok=True)
            for chat_id, message_id in ((sent.chat.id, sent.message_id), *extra):
                with contextlib.suppress(TelegramAPIError):
                    await bot.delete_message(chat_id, message_id)
            return
        fresh = read_log(paths, key, seen)
        seen += len(fresh)
        step = latest(fresh) or step
        waiting = t("progress.queued")
        shown = (step or activity_of(paths, key)) if status == "running" else waiting
        if shown != last:
            last = shown
            await _edit(bot, sent, shown + footer(paths.slot))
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
