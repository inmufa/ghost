from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost import intent
from ghost.bot.stack import submit
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, route

router = Router(name="text")


@router.message(F.text & ~F.text.startswith("/"))
async def command_text(
    message: Message, bot: Bot, paths: StatePaths, registry: ProjectRegistry
) -> None:
    project, body = route(message.text or "", registry.get())
    kind = "question" if intent.is_question(body) else "owner"
    await submit(message, bot, paths, project, body, kind=kind)
