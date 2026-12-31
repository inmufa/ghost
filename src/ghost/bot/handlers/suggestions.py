from aiogram import Bot, Router
from aiogram.types import CallbackQuery, Message

from ghost import runner, suggestions
from ghost.bot.callbacks import SuggestCb
from ghost.bot.progress import show
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="suggestions")


@router.callback_query(SuggestCb.filter())
async def decide(
    query: CallbackQuery, callback_data: SuggestCb, bot: Bot, paths: StatePaths
) -> None:
    task = callback_data.task
    payload = suggestions.take(paths, task, callback_data.key)
    is_start = callback_data.action == "start"
    if payload is None:
        await query.answer(t("suggest.stale"))
    else:
        await query.answer(t("suggest.started" if is_start else "suggest.skipped"))
    run_file = runner.launch(paths, payload, task) if payload and is_start else None
    if not isinstance(query.message, Message):
        return
    await query.message.edit_reply_markup(reply_markup=None)
    if run_file:
        await show(bot, paths, query.message, task, run_file.stem)
