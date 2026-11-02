import contextlib
import json
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, ReactionTypeEmoji, ReplyParameters

from ghost import control, inbox, runner, slots
from ghost.bot.progress import tag, track
from ghost.locales import t
from ghost.paths import StatePaths

log = logging.getLogger(__name__)
QUOTE_LIMIT = 4000
SEEN = "👀"


def with_quote(message: Message, text: str) -> str:
    """Put the message being replied to in front of the owner's text."""
    quote = getattr(message, "quote", None)
    original = getattr(message, "reply_to_message", None)
    quoted = (quote.text if quote else "") or (
        (original.text or original.caption or "") if original else ""
    )
    if not quoted:
        return text
    return f"{t('quote.line', quoted=quoted[:QUOTE_LIMIT])}\n{text}"


def reply_to(message_id: int | None) -> ReplyParameters | None:
    if not message_id:
        return None
    return ReplyParameters(message_id=message_id, allow_sending_without_reply=True)


def _notice(paths: StatePaths) -> dict:
    try:
        return json.loads(paths.stack_notice.read_text())
    except (OSError, ValueError):
        return {}


async def drop_notice(bot: Bot, paths: StatePaths) -> None:
    notice = _notice(paths)
    paths.stack_notice.unlink(missing_ok=True)
    if notice:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(notice["chat_id"], notice["message_id"])


async def _show_queued(bot: Bot, message: Message, paths: StatePaths) -> None:
    """One 'Queued (N)' notice for the whole stack, edited instead of repeated."""
    text = t("stack.queued", count=len(control.stacked(paths)))
    notice = _notice(paths)
    if notice:
        with contextlib.suppress(TelegramAPIError):
            await bot.edit_message_text(
                text, chat_id=notice["chat_id"], message_id=notice["message_id"]
            )
        return
    sent = await message.reply(text)
    body = {"chat_id": sent.chat.id, "message_id": sent.message_id}
    paths.stack_notice.write_text(json.dumps(body))


async def _cleanup(bot: Bot, entries: list[dict]) -> None:
    for entry in entries:
        for message_id in entry.get("cleanup", []):
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_message(entry["chat_id"], message_id)


async def flush(bot: Bot, paths: StatePaths) -> int:
    """Run every stacked message as one combined command."""
    entries = control.take_stack(paths)
    await drop_notice(bot, paths)
    if not entries:
        return 0
    last = entries[-1]
    project = next((e["project"] for e in reversed(entries) if e.get("project")), None)
    alone = len(entries) == 1 and last.get("kind") == "question"
    payload = {
        "source": "bot",
        "kind": "question" if alone else "owner",
        "text": control.combine([e["text"] for e in entries]),
        "reply_to": last.get("reply_to"),
    }
    run_file = runner.launch(paths, payload, project)
    sent = await bot.send_message(
        last["chat_id"],
        t("ack", tag=tag(project or "")),
        reply_parameters=reply_to(last.get("reply_to")),
    )
    slots.link(paths, sent.message_id, paths.slot)
    await _cleanup(bot, entries)
    track(bot, sent, paths, run_file.stem)
    return len(entries)


def busy(paths: StatePaths) -> bool:
    queued = bool(control.queued_runs(paths))
    return queued or control.owner_busy(paths) or runner.is_busy(paths)


async def flush_if_idle(bot: Bot, paths: StatePaths) -> None:
    for slot in slots.names(paths):
        sp = paths.at(slot)
        if not control.stacked(sp):
            if sp.stack_notice.exists():
                await drop_notice(bot, sp)
            continue
        if not busy(sp):
            await flush(bot, sp)


def resolve(paths: StatePaths, message: Message, project: str | None) -> str:
    """Named project, else the session replied to, else the current session."""
    if project:
        return slots.name_of(project)
    original = getattr(message, "reply_to_message", None)
    replied = slots.of_message(paths, original.message_id) if original else ""
    return replied or slots.current(paths) or slots.GENERAL


async def _seen(bot: Bot, message: Message) -> None:
    try:
        await bot.set_message_reaction(
            message.chat.id, message.message_id, [ReactionTypeEmoji(emoji=SEEN)]
        )
    except TelegramAPIError as error:
        log.warning("reaction failed: %s", error)


async def submit(  # noqa: PLR0913
    message: Message,
    bot: Bot,
    paths: StatePaths,
    project: str | None,
    text: str,
    *,
    cleanup: list[int] | None = None,
    kind: str = "owner",
) -> None:
    """Feed the live session, else queue; queued messages run together when idle."""
    slot = resolve(paths, message, project)
    project = slots.project_of(slot)
    paths = slots.scoped(paths, slot)
    slots.link(paths, message.message_id, slot)
    entry = {
        "text": control.stamp(with_quote(message, text), message.date.timestamp()),
        "project": project,
        "kind": kind,
        "chat_id": message.chat.id,
        "reply_to": message.message_id,
        "cleanup": list(cleanup or []),
    }
    if inbox.offer(paths, entry):
        await _seen(bot, message)
        await _cleanup(bot, [entry])
        return
    control.stack(paths, entry)
    if busy(paths):
        await _show_queued(bot, message, paths)
        return
    await flush(bot, paths)
