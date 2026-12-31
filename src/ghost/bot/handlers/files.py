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


def _target(paths: StatePaths, message: Message, name: str) -> Path:
    safe = SAFE.sub("_", name)[-NAME_LIMIT:]
    return paths.attachments / f"{message.chat.id}-{message.message_id}-{safe}"


@router.message(F.document | F.photo)
async def receive_file(
    message: Message, bot: Bot, paths: StatePaths, registry: ProjectRegistry
) -> None:
    if message.document:
        media, name = message.document, message.document.file_name or "file"
    else:
        media, name = message.photo[-1], "photo.jpg"
    target = _target(paths, message, name)
    try:
        await bot.download(media, destination=target)
    except TelegramBadRequest:
        await message.answer(t("file.too_big"))
        return
    project, body = address(paths, message, message.caption or "", registry.get())
    note = t("file.attached", path=target, name=name)
    await submit(message, bot, paths, project, f"{body}\n{note}".strip())
