import asyncio
import contextlib
import json
from collections.abc import Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ghost import ledger
from ghost.bot.formatting import esc, to_html
from ghost.bot.limitline import footer
from ghost.locales import t
from ghost.paths import StatePaths

TICK_SECONDS = 1
DOT_CYCLE = 4
MAX_TICKS = 3600
MESSAGE_LIMIT = 3500
THINKING = "thinking"
FINAL = {"ok", "plan", "timeout", "empty", "crashed", "cancelled", "limit", "failed"}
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


def split_messages(entries: list[dict], *, closing: bool) -> tuple[list[str], str]:
    """Assistant messages to keep as their own Telegram messages, and the step to show."""
    last = (
        len(entries) - 1
        if closing and entries and entries[-1].get("kind") == "text"
        else len(entries)
    )
    kept: list[str] = []
    step = ""
    for entry in entries[:last]:
        body = render(entry)
        if not body:
            continue
        if entry.get("kind") == "text":
            kept.append(body)
            step = ""
        else:
            step = body
    return kept, step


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
    seen = 0
    shown = ""
    for tick in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        fresh = read_log(paths, key, seen)
        seen += len(fresh)
        done = status in FINAL or (status == "running" and orphaned(paths, key))
        kept, step = split_messages(fresh, closing=done)
        for body in kept:
            await _edit(bot, sent, body)
            with contextlib.suppress(TelegramAPIError):
                sent = await bot.send_message(sent.chat.id, frame(THINKING, tick))
            shown = ""
        shown = step or shown
        if done:
            (paths.activity / f"{key}.log").unlink(missing_ok=True)
            doomed = [(sent.chat.id, sent.message_id), *extra]
            for chat_id, message_id in doomed:
                with contextlib.suppress(TelegramAPIError):
                    await bot.delete_message(chat_id, message_id)
            return
        if shown and status == "running":
            await _edit(bot, sent, shown + footer())
        else:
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
