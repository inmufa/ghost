from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import slots
from ghost.bot import sessions
from ghost.bot.callbacks import SessionCb
from ghost.bot.keyboards import sessions_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry

router = Router(name="sessions")


def _markup(paths: StatePaths, registry: ProjectRegistry):
    found = sessions.overview(paths, registry.get())
    return sessions_keyboard(found, slots.current(paths) or slots.GENERAL)


@router.message(Command("sessions"))
async def show_sessions(
    message: Message, paths: StatePaths, registry: ProjectRegistry
) -> None:
    await message.answer(t("sessions.head"), reply_markup=_markup(paths, registry))


@router.callback_query(SessionCb.filter())
async def pick_session(
    query: CallbackQuery,
    callback_data: SessionCb,
    paths: StatePaths,
    registry: ProjectRegistry,
) -> None:
    slot = callback_data.slot
    if callback_data.action == "stop":
        sessions.stop(paths, slots.project_of(slot) or slots.GENERAL)
        await query.answer(t("session.stopping", slot=slot))
    else:
        slots.choose(paths, slot)
        await query.answer(t("session.chosen", slot=slot))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=_markup(paths, registry))
