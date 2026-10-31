from aiogram import Router
from aiogram.types import CallbackQuery, Message

from ghost import questions, runner
from ghost.bot.callbacks import AskCb
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="questions")


@router.callback_query(AskCb.filter())
async def pick(query: CallbackQuery, callback_data: AskCb, paths: StatePaths) -> None:
    found = questions.answer(paths, callback_data.key, callback_data.index)
    if found is None:
        await query.answer(t("ask.handled"))
        return
    question, choice = found
    text = t("ask.followup", question=question.text, answer=choice)
    runner.launch(paths, {"source": "bot", "text": text}, question.project)
    await query.answer(t("ask.answered"))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)
