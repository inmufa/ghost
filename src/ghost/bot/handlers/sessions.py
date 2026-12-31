from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from ghost import accounts, chat, slots, transcripts
from ghost.adopt import adopt
from ghost.bot import sessions
from ghost.bot.callbacks import AdoptCb, SessionCb
from ghost.bot.formatting import esc
from ghost.bot.keyboards import sessions_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.settings import Settings

router = Router(name="sessions")
RECENT = 5


def _markup(
    settings: Settings, paths: StatePaths, registry: ProjectRegistry
) -> InlineKeyboardMarkup:
    found = sessions.overview(paths, registry.get())
    directory = settings.ACCOUNTS[accounts.active(paths, settings.ACCOUNTS)]
    recent = transcripts.recent(directory, RECENT, chat.session_ids(paths))
    others = [(r.session, f"{r.title} ({transcripts.ago(r.used)})") for r in recent]
    return sessions_keyboard(found, slots.current(paths) or slots.GENERAL, others)


@router.message(Command("sessions"))
async def show_sessions(
    message: Message, settings: Settings, paths: StatePaths, registry: ProjectRegistry
) -> None:
    await message.answer(
        t("sessions.head"), reply_markup=_markup(settings, paths, registry)
    )


@router.callback_query(AdoptCb.filter())
async def take_over(
    query: CallbackQuery, callback_data: AdoptCb, settings: Settings, paths: StatePaths
) -> None:
    account = accounts.active(paths, settings.ACCOUNTS)
    try:
        item = adopt(paths, settings.ACCOUNTS[account], account, callback_data.session)
        text = t("session.adopted", title=esc(item.title))
    except ValueError as error:
        text = esc(str(error))
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.answer(text)


@router.callback_query(SessionCb.filter())
async def pick_session(
    query: CallbackQuery,
    callback_data: SessionCb,
    settings: Settings,
    paths: StatePaths,
    registry: ProjectRegistry,
) -> None:
    slot = callback_data.slot
    if callback_data.action == "stop":
        sessions.stop(paths, slot)
        await query.answer(t("session.stopping", slot=slot))
    else:
        slots.choose(paths, slot)
        await query.answer(t("session.chosen", slot=slot))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(
            reply_markup=_markup(settings, paths, registry)
        )
