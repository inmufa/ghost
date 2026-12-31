from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost.bot.stack import address, submit
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry

router = Router(name="text")


@router.message(F.text & ~F.text.startswith("/"))
async def command_text(
    message: Message, bot: Bot, paths: StatePaths, registry: ProjectRegistry
) -> None:
    project, body = address(paths, message, message.text or "", registry.get())
    await submit(message, bot, paths, project, body)
