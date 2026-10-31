from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import control
from ghost.bot.callbacks import ControlCb
from ghost.bot.keyboards import control_keyboard
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="controls")


def stop_text(paths: StatePaths) -> str:
    result = control.stop(paths)
    outcome = t("stop.killed" if result.killed else "stop.idle")
    return t("stop.done", outcome=outcome, cancelled=result.cancelled)


def pause_text(paths: StatePaths) -> str:
    control.pause(paths)
    return t("pause.done")


def resume_text(paths: StatePaths) -> str:
    return t("resume.done", released=control.resume(paths))


ACTIONS = {"stop": stop_text, "pause": pause_text, "resume": resume_text}


@router.message(Command("stop"))
async def stop(message: Message, paths: StatePaths) -> None:
    await message.answer(stop_text(paths))


@router.message(Command("pause"))
async def pause(message: Message, paths: StatePaths) -> None:
    await message.answer(pause_text(paths))


@router.message(Command("resume"))
async def resume(message: Message, paths: StatePaths) -> None:
    await message.answer(resume_text(paths))


@router.callback_query(ControlCb.filter(F.action.in_(ACTIONS)))
async def press(
    query: CallbackQuery, callback_data: ControlCb, paths: StatePaths
) -> None:
    text = ACTIONS[callback_data.action](paths)
    await query.answer(t(f"button.{callback_data.action}"))
    if isinstance(query.message, Message):
        keyboard = control_keyboard(paused=control.is_paused(paths))
        await query.message.answer(text, reply_markup=keyboard)
