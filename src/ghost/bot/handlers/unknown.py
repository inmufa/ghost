"""Anything no handler takes, removed commands too: the way into the app."""

from aiogram import Router
from aiogram.types import CallbackQuery, Message

from ghost.bot.alerts.buttons import open_keyboard
from ghost.locales import t
from ghost.settings import Settings

router = Router(name="unknown")


@router.message()
async def unknown(message: Message, settings: Settings) -> None:
    await message.answer(t("app.only"), reply_markup=open_keyboard(settings))


@router.callback_query()
async def stale_button(query: CallbackQuery) -> None:
    """A button of an old message: what it did is in the app now."""
    await query.answer(t("app.only"), show_alert=True)
