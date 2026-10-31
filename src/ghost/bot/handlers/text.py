from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost import control, intent, runner
from ghost.bot.progress import tag, track
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, route

router = Router(name="text")


@router.message(F.text & ~F.text.startswith("/"))
async def command_text(
    message: Message, bot: Bot, paths: StatePaths, registry: ProjectRegistry
) -> None:
    project, body = route(message.text or "", registry.get())
    kind = "question" if intent.is_question(body) else "owner"
    if kind == "owner":
        body = control.combine(control.interrupt(paths), body)
    run_file = runner.launch(
        paths, {"source": "bot", "kind": kind, "text": body}, project
    )
    label = project or ""
    sent = await message.answer(t("ack", tag=tag(label)))
    track(bot, sent, paths, run_file.stem)
