from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost import control, intent, runner
from ghost.bot.progress import tag, track
from ghost.bot.stack import submit, with_quote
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
        await submit(message, bot, paths, project, body)
        return
    payload = {
        "source": "bot",
        "kind": kind,
        "text": control.stamp(with_quote(message, body), message.date.timestamp()),
        "reply_to": message.message_id,
    }
    run_file = runner.launch(paths, payload, project)
    sent = await message.reply(t("ack", tag=tag(project or "")))
    track(bot, sent, paths, run_file.stem)
