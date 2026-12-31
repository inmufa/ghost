from aiogram import Bot, Router
from aiogram.types import CallbackQuery, Message

from ghost import pushes, runner
from ghost.bot.callbacks import PushCb
from ghost.bot.progress import show
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="pushes")


@router.callback_query(PushCb.filter())
async def approve(
    query: CallbackQuery, callback_data: PushCb, bot: Bot, paths: StatePaths
) -> None:
    slot = callback_data.slot
    payload = pushes.approve(paths, slot)
    await query.answer(t("push.started" if payload else "push.stale"))
    run_file = runner.launch(paths, payload, slot) if payload else None
    if not isinstance(query.message, Message):
        return
    await query.message.edit_reply_markup(reply_markup=None)
    if run_file:
        await show(bot, paths, query.message, slot, run_file.stem)
