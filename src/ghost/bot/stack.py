import contextlib

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, ReplyParameters

from ghost import control, runner
from ghost.bot.progress import tag, track
from ghost.locales import t
from ghost.paths import StatePaths

QUOTE_LIMIT = 4000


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


async def _delete_notices(bot: Bot, notices: list[tuple[int, int]]) -> None:
    """Remove the 'Queued' notices as soon as their messages start running."""
    for chat_id, message_id in notices:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(chat_id, message_id)


async def flush(bot: Bot, paths: StatePaths) -> int:
    """Run every stacked owner message as one combined command."""
    entries = control.take_stack(paths)
    if not entries:
        return 0
    last = entries[-1]
    project = next((e["project"] for e in reversed(entries) if e.get("project")), None)
    payload = {
        "source": "bot",
        "kind": "owner",
        "text": control.combine(
            [control.stamp(e["text"], e.get("sent_at")) for e in entries]
        ),
        "reply_to": last.get("reply_to"),
    }
    run_file = runner.launch(paths, payload, project)
    sent = await bot.send_message(
        last["chat_id"],
        t("ack", tag=tag(project or "")),
        reply_parameters=reply_to(last.get("reply_to")),
    )
    cleanup = [(e["chat_id"], mid) for e in entries for mid in e.get("cleanup", [])]
    await _delete_notices(bot, cleanup)
    track(bot, sent, paths, run_file.stem)
    return len(entries)


async def flush_if_idle(bot: Bot, paths: StatePaths) -> None:
    if control.stacked(paths) and not control.owner_busy(paths):
        await flush(bot, paths)


async def submit(
    message: Message,
    bot: Bot,
    paths: StatePaths,
    project: str | None,
    text: str,
    cleanup: list[int] | None = None,
) -> None:
    """Queue an owner message; it runs now if idle, else after the current one."""
    entry = {
        "text": with_quote(message, text),
        "project": project,
        "chat_id": message.chat.id,
        "reply_to": message.message_id,
        "sent_at": message.date.timestamp(),
        "cleanup": list(cleanup or []),
    }
    if control.owner_busy(paths):
        count = len(control.stacked(paths)) + 1
        notice = await message.reply(t("stack.queued", count=count))
        entry["cleanup"].append(notice.message_id)
    control.stack(paths, entry)
    await flush_if_idle(bot, paths)
