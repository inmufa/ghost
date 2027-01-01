from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import chat, control, models, runner, slots
from ghost.bot import sessions, topics
from ghost.bot.callbacks import ControlCb, EffortCb, ModelCb
from ghost.bot.keyboards import control_keyboard, model_keyboard
from ghost.bot.progress import track
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="controls")
PREVIEW = 120


def stop_text(paths: StatePaths, project: str = "") -> str:
    result = sessions.stop(paths, project)
    outcome = t("stop.killed" if result.killed else "stop.idle")
    return t("stop.done", outcome=outcome, cancelled=result.cancelled)


def pause_text(paths: StatePaths) -> str:
    control.pause(paths)
    return t("pause.done")


def resume_text(paths: StatePaths) -> str:
    return t("resume.done", released=control.resume(paths))


ACTIONS = {"stop": stop_text, "pause": pause_text, "resume": resume_text}


@router.callback_query(ControlCb.filter(F.action.in_(ACTIONS)))
async def press(
    query: CallbackQuery, callback_data: ControlCb, paths: StatePaths
) -> None:
    text = ACTIONS[callback_data.action](paths)
    await query.answer(t(f"button.{callback_data.action}"))
    if isinstance(query.message, Message):
        keyboard = control_keyboard(paused=control.is_paused(paths))
        await query.message.answer(text, reply_markup=keyboard)


@router.message(Command("compact"))
async def compact_chat(message: Message, bot: Bot, paths: StatePaths) -> None:
    live = chat.threads(paths)
    if not live:
        await message.answer(t("compact.none"))
        return
    words = (message.text or "").split(maxsplit=1)
    arg = words[1].strip() if len(words) > 1 else ""
    first, _, rest = arg.partition(" ")
    here = topics.slug_of(paths, message) or slots.GENERAL
    project, focus = (first, rest.strip()) if first in live else (here, arg)
    run_file = runner.launch(
        paths,
        {"source": "bot", "kind": "owner", "text": focus, "compact": True},
        slots.project_of(project),
    )
    sent = await message.answer(t("compact.start", project=project))
    track(bot, sent, slots.scoped(paths, project), run_file.stem)


@router.message(Command("model"))
async def pick_model(message: Message, paths: StatePaths) -> None:
    current = t(
        "model.current",
        name=models.chosen(paths) or models.DEFAULT_LABEL,
        effort=models.effort(paths) or models.DEFAULT_LABEL,
    )
    await message.answer(current, reply_markup=model_keyboard())


@router.callback_query(ModelCb.filter(F.name.in_(models.CHOICES)))
async def chose_model(
    query: CallbackQuery, callback_data: ModelCb, paths: StatePaths
) -> None:
    models.choose(paths, callback_data.name)
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.edit_text(t("model.chosen", name=callback_data.name))


@router.callback_query(EffortCb.filter(F.name.in_(models.EFFORTS)))
async def chose_effort(
    query: CallbackQuery, callback_data: EffortCb, paths: StatePaths
) -> None:
    models.choose_effort(paths, callback_data.name)
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.edit_text(t("effort.chosen", name=callback_data.name))
