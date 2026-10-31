from aiogram import F, Router
from aiogram.types import Message

from ghost import runner
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, route

router = Router(name="text")


@router.message(F.text & ~F.text.startswith("/"))
async def command_text(
    message: Message, paths: StatePaths, registry: ProjectRegistry
) -> None:
    project, body = route(message.text or "", registry.get())
    runner.launch(paths, {"source": "bot", "text": body}, project)
    await message.answer(t("ack", project=project or t("project.general")))
