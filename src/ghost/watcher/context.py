from pathlib import Path

from telethon import TelegramClient
from telethon.tl.custom import Message

NEARBY = 3
SNIPPET = 240
MAX_FILE_BYTES = 5_000_000
FILE_KINDS = ("image/", "text/", "application/pdf")


def _who(message: Message) -> str:
    sender = message.sender
    parts = (getattr(sender, "first_name", ""), getattr(sender, "last_name", ""))
    return " ".join(part for part in parts if part) or "?"


def _line(message: Message) -> str:
    return f"{_who(message)}: {(message.message or '')[:SNIPPET]}".replace("\n", " ")


async def thread_context(client: TelegramClient, message: Message) -> dict:
    context: dict = {}
    if message.is_reply:
        replied = await message.get_reply_message()
        if replied:
            context["reply_to"] = _line(replied)
    before = await client.get_messages(message.chat_id, limit=NEARBY, max_id=message.id)
    nearby = [_line(m) for m in reversed(before) if m.message]
    if nearby:
        context["nearby"] = nearby
    return context


async def save_attachment(message: Message, folder: Path) -> list[str]:
    media = message.file
    if media is None or (media.size or 0) > MAX_FILE_BYTES:
        return []
    if not (media.mime_type or "").startswith(FILE_KINDS):
        return []
    target = folder / f"{message.chat_id}-{message.id}{media.ext or ''}"
    saved = await message.download_media(file=str(target))
    return [str(saved)] if saved else []
