from aiogram import Bot, Router
from aiogram.types import CallbackQuery, Message

from ghost import offers, refusals, runner
from ghost.bot.callbacks import AllowCb
from ghost.bot.progress import show
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="refusals")


@router.callback_query(AllowCb.filter())
async def decide(
    query: CallbackQuery, callback_data: AllowCb, bot: Bot, paths: StatePaths
) -> None:
    task, key = callback_data.task, callback_data.key
    run_file = None
    if callback_data.action == "yes":
        payload = refusals.approve(paths, task, key)
        run_file = runner.launch(paths, payload, task) if payload else None
        await query.answer(t("allow.started" if payload else "allow.stale"))
    else:
        offers.take(paths.refused, task, key)
        await query.answer(t("allow.skipped"))
    if not isinstance(query.message, Message):
        return
    await query.message.edit_reply_markup(reply_markup=None)
    if run_file:
        await show(bot, paths, query.message, task, run_file.stem)
