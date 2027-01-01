from aiogram import Router
from aiogram.types import CallbackQuery, Message

from ghost.app.access import devices
from ghost.bot.callbacks import KnockCb
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="door")


@router.callback_query(KnockCb.filter())
async def answer_knock(
    query: CallbackQuery, callback_data: KnockCb, paths: StatePaths
) -> None:
    is_allowed = callback_data.action == "allow"
    if not devices.settle(paths, callback_data.key, is_allowed=is_allowed):
        text = t("app.knock.old")
    else:
        text = t("app.knock.allowed" if is_allowed else "app.knock.refused")
    await query.answer(text)
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)
