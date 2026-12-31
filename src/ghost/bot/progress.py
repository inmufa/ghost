"""One message per run: it shows the current step and goes away with the answer."""

import asyncio
import contextlib
import json
import time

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
MESSAGE_LIMIT = 300
MINUTE = 60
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
_running: dict[str, asyncio.Task] = {}


def tag(label: str) -> str:
    return t("project.tag", project=label) if label else ""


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


def _note(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= MESSAGE_LIMIT else line[: MESSAGE_LIMIT - 1] + "…"


def render(entries: list[dict], elapsed: float) -> str:
    """The newest step, the remark before it, and its command folded below.

    Text with no step after it is not shown: it may be the answer itself.
    """
    shown = [e for e in entries if e.get("kind") in {"text", "tool"}]
    last = next((i for i, e in reversed([*enumerate(shown)]) if e["kind"] == "tool"), 0)
    clock = f" · {int(elapsed // MINUTE)}m" if elapsed >= MINUTE else ""
    if not shown or shown[last]["kind"] != "tool":
        return f"{THINKING}{clock}"
    step = shown[last]
    remark = next((e for e in reversed(shown[:last]) if e["kind"] == "text"), None)
    lines = [to_html(_note(str(remark["text"])))] if remark else []
    lines.append(f"▸ {esc(str(step.get('text', '')))}{clock}")
    if detail := str(step.get("detail", "")):
        lines.append(f"<blockquote expandable>{esc(detail)}</blockquote>")
    return "\n".join(lines)


def orphaned(paths: StatePaths, key: str) -> bool:
    return all(run.get("key") != key for run in slots.running(paths).values())


def _place(paths: StatePaths, key: str) -> tuple[int, int] | None:
    """Where the run's message is, also after the bot restarted."""
    try:
        data = json.loads((paths.activity / f"{key}.msg").read_text())
        return data["chat_id"], data["message_id"]
    except (OSError, ValueError, KeyError):
        return None


async def clear(bot: Bot, paths: StatePaths, key: str) -> None:
    """Remove the run's message; the answer takes its place."""
    if (job := _running.pop(key, None)) and job is not asyncio.current_task():
        job.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await job
    place = _place(paths, key)
    for suffix in (".msg", ".log"):
        (paths.activity / f"{key}{suffix}").unlink(missing_ok=True)
    if place:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(*place)


async def animate(
    bot: Bot, place: tuple[int, int], paths: StatePaths, key: str
) -> None:
    """Follow the run in its one message until the run ends."""
    entries: list[dict] = []
    last, started = "", 0.0
    for _ in range(MAX_TICKS):
        task = ledger.get(paths, key)
        status = task.status if task else "ok"
        if status in FINAL or (status == "running" and orphaned(paths, key)):
            break
        entries += read_log(paths, key, len(entries))
        shown = t("progress.queued")
        if status == "running":
            started = started or time.time()
            shown = render(entries, time.time() - started)
        if shown != last:
            last = shown
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(
                    shown + footer(paths.slot), chat_id=place[0], message_id=place[1]
                )
        await asyncio.sleep(TICK_SECONDS)
    await clear(bot, paths, key)


def _follow(bot: Bot, place: tuple[int, int], paths: StatePaths, key: str) -> None:
    job = asyncio.create_task(animate(bot, place, paths, key))
    _running[key] = job
    job.add_done_callback(
        lambda done: _running.pop(key, None) if _running.get(key) is done else None
    )


def track(bot: Bot, sent: Message, paths: StatePaths, key: str) -> None:
    place = (sent.chat.id, sent.message_id)
    (paths.activity / f"{key}.msg").write_text(
        json.dumps({"chat_id": place[0], "message_id": place[1], "slot": paths.slot})
    )
    _follow(bot, place, paths, key)


async def show(
    bot: Bot, paths: StatePaths, after: Message, slot: str, key: str
) -> None:
    """Follow a run that a button started, below the message with the button."""
    sent = await after.answer(t("progress.queued"), disable_notification=True)
    track(bot, sent, slots.scoped(paths, slot), key)


def resume(bot: Bot, paths: StatePaths) -> None:
    """After a restart, keep following the messages of earlier runs."""
    for file in paths.activity.glob("*.msg"):
        if place := _place(paths, file.stem):
            slot = json.loads(file.read_text()).get("slot") or slots.GENERAL
            _follow(bot, place, slots.scoped(paths, slot), file.stem)
