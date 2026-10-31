from aiogram import F, Router
from aiogram.types import Message

from ghost import intent, runner
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, route

router = Router(name="text")


@router.message(F.text & ~F.text.startswith("/"))
async def command_text(
    message: Message, paths: StatePaths, registry: ProjectRegistry
) -> None:
    project, body = route(message.text or "", registry.get())
    kind = "question" if intent.is_question(body) else "owner"
    runner.launch(paths, {"source": "bot", "kind": kind, "text": body}, project)
    await message.answer(t("ack", project=project or t("project.general")))
