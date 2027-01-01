from aiogram import Bot, Router
from aiogram.types import CallbackQuery, Message

from ghost import control, followups, slots
from ghost.bot.callbacks import FollowCb
from ghost.bot.stack import flush
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sending import busy

router = Router(name="followups")


@router.callback_query(FollowCb.filter())
async def answer(
    query: CallbackQuery, callback_data: FollowCb, bot: Bot, paths: StatePaths
) -> None:
    data = followups.take(paths, callback_data.name)
    await query.answer()
    if not isinstance(query.message, Message):
        return
    await query.message.edit_reply_markup(reply_markup=None)
    if data is None:
        await query.message.answer(t("followup.gone"))
        return
    if callback_data.action != "continue":
        await query.message.answer(t("followup.ignored"))
        return
    entry = {
        "text": followups.continue_text(data),
        "project": data["project"],
        "kind": "owner",
        "chat_id": query.message.chat.id,
        "reply_to": query.message.message_id,
    }
    paths = slots.scoped(paths, slots.name_of(data["project"]))
    control.stack(paths, entry)
    if not busy(paths):
        await flush(bot, paths)
        return
    await query.message.answer(t("followup.queued"))
