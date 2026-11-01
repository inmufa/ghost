from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import chat, control, models, runner
from ghost.bot.callbacks import ControlCb, ModelCb
from ghost.bot.keyboards import control_keyboard, model_keyboard
from ghost.bot.progress import track
from ghost.bot.stack import flush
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


@router.message(Command("send"))
async def send_stacked(message: Message, bot: Bot, paths: StatePaths) -> None:
    if not control.stacked(paths):
        await message.answer(t("send.empty"))
        return
    control.interrupt_active(paths)
    await flush(bot, paths)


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


def _scope(message: Message) -> str:
    parts = (message.text or "").split(maxsplit=1)
    return parts[1].strip().lower() if len(parts) > 1 else ""


@router.message(Command("new"))
async def new_chat(message: Message, paths: StatePaths) -> None:
    project = _scope(message)
    runs = chat.drop(paths, project) if project else chat.drop_all(paths)
    dropped = control.clear_stack(paths)
    note = t("chat.had", runs=runs) if runs else t("chat.none")
    if dropped:
        note += " " + t("chat.stack", count=dropped)
    await message.answer(t("chat.new", project=project or "all", note=note))


@router.message(Command("compact"))
async def compact_chat(message: Message, bot: Bot, paths: StatePaths) -> None:
    live = chat.threads(paths)
    if not live:
        await message.answer(t("compact.none"))
        return
    arg = _scope(message)
    first, _, rest = arg.partition(" ")
    project = first if first in live else max(live, key=live.__getitem__)
    focus = rest.strip() if first in live else arg
    run_file = runner.launch(
        paths,
        {"source": "bot", "kind": "owner", "text": focus, "compact": True},
        project,
    )
    sent = await message.answer(t("compact.start", project=project))
    track(bot, sent, paths, run_file.stem)


@router.message(Command("clear"))
async def clear_chat(message: Message, paths: StatePaths) -> None:
    result = control.stop(paths)
    chat.drop_all(paths)
    outcome = t("stop.killed" if result.killed else "stop.idle")
    await message.answer(t("chat.cleared", outcome=outcome, cancelled=result.cancelled))


@router.message(Command("model"))
async def pick_model(message: Message) -> None:
    await message.answer(t("model.pick"), reply_markup=model_keyboard())


@router.callback_query(ModelCb.filter(F.name.in_(models.CHOICES)))
async def chose_model(
    query: CallbackQuery, callback_data: ModelCb, paths: StatePaths
) -> None:
    models.choose(paths, callback_data.name)
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.edit_text(t("model.chosen", name=callback_data.name))
