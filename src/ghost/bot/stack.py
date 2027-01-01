import asyncio
import contextlib
import json
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, ReactionTypeEmoji

from ghost import control, files, inbox, intent, runner, slots, suggestions, talk
from ghost.bot import heard, topics
from ghost.bot.formatting import esc
from ghost.bot.progress import tag, track
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project, route

log = logging.getLogger(__name__)
QUOTE_LIMIT = 4000
SEEN = "👀"
_notice_lock = asyncio.Lock()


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
    async with _notice_lock:
        await _update_notice(bot, message, paths)


async def _update_notice(bot: Bot, message: Message, paths: StatePaths) -> None:
    text = t("stack.queued", count=len(control.stacked(paths)))
    notice = _notice(paths)
    if notice:
        with contextlib.suppress(TelegramAPIError):
            await bot.edit_message_text(
                text, chat_id=notice["chat_id"], message_id=notice["message_id"]
            )
        return
    sent = await message.reply(text, disable_notification=True)
    body = {"chat_id": sent.chat.id, "message_id": sent.message_id}
    files.write_json(paths.stack_notice, body)


async def flush(bot: Bot, paths: StatePaths) -> int:
    """Run every stacked message as one combined command."""
    entries = control.take_stack(paths)
    await drop_notice(bot, paths)
    if not entries:
        return 0
    last = entries[-1]
    project = next((e["project"] for e in reversed(entries) if e.get("project")), None)
    text = control.combine([e["text"] for e in entries])
    payload = {
        "source": "bot",
        "kind": "owner",
        "text": suggestions.absorb(paths, project or "", text),
        "reply_to": last.get("reply_to"),
    }
    if any(e.get("allow_push") for e in entries):
        payload["allow_push"] = True
    run_file = runner.launch(paths, payload, project)
    heard.keep(paths, run_file.stem, entries)
    sent = await topics.post(
        bot,
        paths,
        last["chat_id"],
        paths.slot,
        t("ack", tag=tag(project or "")),
        reply_parameters=topics.anchor(last.get("reply_to")),
        disable_notification=True,
    )
    slots.link(paths, sent.message_id, paths.slot)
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


def address(
    paths: StatePaths, message: Message, text: str, projects: dict[str, Project]
) -> tuple[str | None, str]:
    """(project, text): a project named first counts only in the main chat."""
    if topics.slug_of(paths, message):
        return None, text.strip()
    return route(text, projects)


def resolve(paths: StatePaths, message: Message, project: str | None) -> str:
    """The topic's task, a named project, the one replied to, else the current one."""
    if here := topics.slug_of(paths, message):
        return here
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


async def _point_to_topic(message: Message, paths: StatePaths, slot: str) -> None:
    """Sent from the main chat, handled in a topic: say where the answer will be."""
    if link := topics.link(paths, slot):
        await message.reply(t("routed", link=link, slot=esc(slot)))


async def submit(
    message: Message,
    bot: Bot,
    paths: StatePaths,
    project: str | None,
    text: str,
    transcript: dict | None = None,
) -> None:
    """Feed the live session, else queue; queued messages run together when idle."""
    slot = resolve(paths, message, project)
    project = slots.project_of(slot)
    paths = slots.scoped(paths, slot)
    slots.link(paths, message.message_id, slot)
    same_place = topics.of_message(message) == topics.of(paths, slot)
    if not same_place:
        await _point_to_topic(message, paths, slot)
    talk.add(paths, slot, "me", transcript["text"] if transcript else text)
    entry = {
        "text": control.stamp(with_quote(message, text), message.date.timestamp()),
        "project": project,
        "kind": "owner",
        "allow_push": intent.asks_push(text),
        "chat_id": message.chat.id,
        "reply_to": message.message_id if same_place else None,
        "heard": transcript,
    }
    if key := inbox.offer(paths, entry):
        heard.keep(paths, key, [entry])
        await _seen(bot, message)
        return
    control.stack(paths, entry)
    if busy(paths):
        await _show_queued(bot, message, paths)
        return
    await flush(bot, paths)
