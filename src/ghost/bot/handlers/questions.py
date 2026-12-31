from aiogram import Bot, Router
from aiogram.types import CallbackQuery, Message

from ghost import questions, runner, slots
from ghost.bot.callbacks import AskCb
from ghost.bot.formatting import esc
from ghost.bot.progress import show
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="questions")


@router.callback_query(AskCb.filter())
async def pick(
    query: CallbackQuery, callback_data: AskCb, bot: Bot, paths: StatePaths
) -> None:
    found = questions.answer(paths, callback_data.key, callback_data.index)
    if found is None:
        await query.answer(t("ask.handled"))
        return
    question, choice = found
    text = t("ask.followup", question=question.text, answer=choice)
    run_file = runner.launch(paths, {"source": "bot", "text": text}, question.project)
    await query.answer(t("ask.answered"))
    if isinstance(query.message, Message):
        chosen = f"{query.message.html_text}\n\n→ <b>{esc(choice)}</b>"
        await query.message.edit_text(chosen, reply_markup=None)
        slot = slots.name_of(question.project)
        await show(bot, paths, query.message, slot, run_file.stem)
