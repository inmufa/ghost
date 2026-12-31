import asyncio
import re
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

from ghost.bot.stack import address, submit
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry

router = Router(name="files")
SAFE = re.compile(r"[^A-Za-z0-9._-]+")
NAME_LIMIT = 80
ALBUM_SECONDS = 1.5
_albums: dict[str, list[Message]] = {}


def _target(paths: StatePaths, message: Message, name: str) -> Path:
    safe = SAFE.sub("_", name)[-NAME_LIMIT:]
    return paths.attachments / f"{message.chat.id}-{message.message_id}-{safe}"


async def _whole_album(message: Message) -> list[Message]:
    """Telegram sends an album as separate messages; the first one takes them all."""
    group = message.media_group_id
    if not group:
        return [message]
    if group in _albums:
        _albums[group].append(message)
        return []
    _albums[group] = [message]
    await asyncio.sleep(ALBUM_SECONDS)
    return sorted(_albums.pop(group), key=lambda one: one.message_id)


async def _save(message: Message, bot: Bot, paths: StatePaths) -> str:
    if message.document:
        media, name = message.document, message.document.file_name or "file"
    else:
        media, name = message.photo[-1], "photo.jpg"
    target = _target(paths, message, name)
    try:
        await bot.download(media, destination=target)
    except TelegramBadRequest:
        await message.answer(t("file.too_big"))
        return ""
    return t("file.attached", path=target, name=name)


@router.message(F.document | F.photo)
async def receive_file(
    message: Message, bot: Bot, paths: StatePaths, registry: ProjectRegistry
) -> None:
    album = await _whole_album(message)
    if not album:
        return
    notes = [note for one in album if (note := await _save(one, bot, paths))]
    if not notes:
        return
    caption = next((one.caption for one in album if one.caption), "")
    project, body = address(paths, message, caption, registry.get())
    await submit(message, bot, paths, project, "\n".join([body, *notes]).strip())
