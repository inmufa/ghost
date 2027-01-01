from aiogram import Router
from aiogram.types import CallbackQuery, Message

from ghost import control, followups, slots
from ghost.bot.callbacks import FollowCb
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sending import busy, start_stack

router = Router(name="followups")


@router.callback_query(FollowCb.filter())
async def answer(
    query: CallbackQuery, callback_data: FollowCb, paths: StatePaths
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
    }
    paths = slots.scoped(paths, slots.name_of(data["project"]))
    control.stack(paths, entry)
    if not busy(paths):
        start_stack(paths)
        await query.message.answer(t("followup.started"))
        return
    await query.message.answer(t("followup.queued"))
