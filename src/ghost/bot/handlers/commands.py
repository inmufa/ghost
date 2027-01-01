from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from ghost import chat_lookup, control, outbox, pending, slots
from ghost.bot.alerts.buttons import open_keyboard
from ghost.bot.formatting import esc
from ghost.bot.keyboards import control_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.settings import Settings

router = Router(name="commands")


@router.message(CommandStart())
async def start(message: Message, settings: Settings) -> None:
    await message.answer(t("app.only"), reply_markup=open_keyboard(settings))


@router.message(Command("status"))
async def status(
    message: Message, paths: StatePaths, registry: ProjectRegistry
) -> None:
    paused = control.is_paused(paths)
    running = ", ".join(sorted(slots.running(paths)))
    worker = t("status.sessions", running=esc(running)) if running else t("status.idle")
    await message.answer(
        t(
            "status",
            worker=worker,
            paused=t("yes" if paused else "no"),
            queued=len(list(paths.runs.glob("*.json"))),
            reports=len(outbox.waiting(paths)),
            drafts=len(pending.drafts(paths)),
            projects=esc(", ".join(registry.get())),
        ),
        reply_markup=control_keyboard(paused=paused),
    )


@router.message(Command("chats"))
async def find_chats(
    message: Message, command: CommandObject, paths: StatePaths
) -> None:
    query = (command.args or "").strip()
    if not query:
        await message.answer(t("chats.usage"))
        return
    chat_lookup.ask(paths, query)
    await message.answer(t("chats.asked", query=esc(query)))
