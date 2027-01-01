import asyncio
import logging

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from playwright.sync_api import Error as BrowserError

from ghost import signin
from ghost.bot.callbacks import PadCb
from ghost.bot.keyboards import pad_keyboard
from ghost.locales import t
from ghost.settings import Settings
from ghost.web import WebError

router = Router(name="signin")
log = logging.getLogger(__name__)
pads: dict[int, signin.Pad] = {}


def pad_text(pad: signin.Pad) -> str:
    dots = "● " * len(pad.digits) + "○ " * (signin.CODE_LENGTH - len(pad.digits))
    return t("login.code", dots=dots.strip())


@router.message(Command("login"))
async def log_in(message: Message, command: CommandObject, settings: Settings) -> None:
    if (command.args or "").strip().lower() != "hh":
        await message.answer(t("login.usage"))
        return
    if not settings.SIGN_IN_EMAIL:
        await message.answer(t("login.no_email"))
        return
    shown = await message.answer(t("login.asking"))
    pad = signin.Pad(message_id=shown.message_id)
    loop = asyncio.get_running_loop()

    async def show() -> None:
        pads[pad.message_id] = pad
        await shown.edit_text(pad_text(pad), reply_markup=pad_keyboard())

    def code() -> str:
        """Runs in the browser's thread."""
        asyncio.run_coroutine_threadsafe(show(), loop).result()
        return pad.wait()

    try:
        outcome = await asyncio.to_thread(
            signin.hh, settings.WEB_PROFILE, settings.SIGN_IN_EMAIL, code
        )
    except WebError:
        outcome = "busy"
    except BrowserError as error:
        log.warning("sign-in stopped: %s", type(error).__name__)
        outcome = "changed"
    finally:
        pads.pop(pad.message_id, None)
    await shown.edit_text(t(f"login.{outcome}"))


@router.callback_query(PadCb.filter())
async def press(query: CallbackQuery, callback_data: PadCb) -> None:
    if not isinstance(query.message, Message):
        await query.answer()
        return
    pad = pads.get(query.message.message_id)
    if pad is None:
        await query.answer(t("login.old"))
        await query.message.edit_reply_markup(reply_markup=None)
        return
    before = pad.digits
    if pad.closed:
        await query.answer()
        return
    pad.press(callback_data.key)
    await query.answer()
    if pad.closed:
        await query.message.edit_text(t("login.checking"))
    elif pad.digits != before:
        await query.message.edit_text(pad_text(pad), reply_markup=pad_keyboard())
