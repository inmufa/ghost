from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from ghost import control, outbox, pending
from ghost.bot.formatting import esc
from ghost.bot.keyboards import approval_keyboard, control_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project

router = Router(name="commands")


@router.message(CommandStart())
@router.message(Command("help"))
async def start(message: Message) -> None:
    await message.answer(t("help"))


@router.message(Command("status"))
async def status(
    message: Message, paths: StatePaths, projects: dict[str, Project]
) -> None:
    paused = control.is_paused(paths)
    active = control.active_project(paths)
    worker = t("status.running", project=esc(active)) if active else t("status.idle")
    await message.answer(
        t(
            "status",
            worker=worker,
            paused=t("yes" if paused else "no"),
            queued=len(list(paths.runs.glob("*.json"))),
            reports=len(outbox.waiting(paths)),
            drafts=len(pending.drafts(paths)),
            projects=esc(", ".join(projects)),
        ),
        reply_markup=control_keyboard(paused=paused),
    )


@router.message(Command("pending"))
async def show_pending(message: Message, paths: StatePaths) -> None:
    drafts = pending.drafts(paths)
    if not drafts:
        await message.answer(t("pending.none"))
        return
    for draft in drafts:
        await message.answer(
            t("draft", key=esc(draft.key), text=esc(draft.text)),
            reply_markup=approval_keyboard(draft.key),
        )
