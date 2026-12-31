from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import chat, closing, control, models, runner, slots
from ghost.bot import sessions, topics
from ghost.bot.callbacks import ControlCb, EffortCb, ModelCb, QueueCb
from ghost.bot.formatting import esc
from ghost.bot.keyboards import control_keyboard, model_keyboard, queue_keyboard
from ghost.bot.progress import track
from ghost.bot.stack import drop_notice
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


@router.message(Command("stop"))
async def stop(message: Message, paths: StatePaths) -> None:
    await message.answer(stop_text(paths, _scope(message, paths)))


@router.message(Command("send"))
async def send_stacked(message: Message, bot: Bot, paths: StatePaths) -> None:
    await message.answer(await sessions.send(bot, paths, _scope(message, paths)))


@router.message(Command("queue"))
async def show_queue(message: Message, paths: StatePaths) -> None:
    lines = sessions.queue_lines(paths, PREVIEW)
    if not lines:
        await message.answer(t("queue.empty"))
        return
    body = t("queue.all", lines=esc("\n".join(lines)))
    await message.answer(body, reply_markup=queue_keyboard())


@router.callback_query(QueueCb.filter())
async def queue_action(
    query: CallbackQuery, callback_data: QueueCb, bot: Bot, paths: StatePaths
) -> None:
    if callback_data.action == "drop":
        text = t("queue.dropped", count=sessions.clear(paths))
        for sp in sessions.targets(paths, ""):
            await drop_notice(bot, sp)
    else:
        text = await sessions.send(bot, paths)
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.edit_text(text)


@router.callback_query(ControlCb.filter(F.action.in_(ACTIONS)))
async def press(
    query: CallbackQuery, callback_data: ControlCb, paths: StatePaths
) -> None:
    text = ACTIONS[callback_data.action](paths)
    await query.answer(t(f"button.{callback_data.action}"))
    if isinstance(query.message, Message):
        keyboard = control_keyboard(paused=control.is_paused(paths))
        await query.message.answer(text, reply_markup=keyboard)


def _scope(message: Message, paths: StatePaths) -> str:
    """The task a command names, else the task of the topic it was sent in."""
    parts = (message.text or "").split(maxsplit=1)
    named = parts[1].strip().lower() if len(parts) > 1 else ""
    return named or topics.slug_of(paths, message)


@router.message(Command("close"))
async def close_task(message: Message, bot: Bot, paths: StatePaths) -> None:
    slug = _scope(message, paths)
    if not slug:
        await message.answer(t("close.usage"))
        return
    try:
        item = closing.close(paths, slug)
    except ValueError as error:
        await message.answer(esc(str(error)))
        return
    text = t("close.done", title=esc(item.title), slug=item.slug)
    await bot.send_message(message.chat.id, text)


@router.message(Command("new", "clear"))
async def new_chat(message: Message, paths: StatePaths) -> None:
    project = _scope(message, paths) or slots.GENERAL
    runs = chat.drop(paths, project)
    dropped = sessions.clear(paths, project)
    note = t("chat.had", runs=runs) if runs else t("chat.none")
    if dropped:
        note += " " + t("chat.stack", count=dropped)
    await message.answer(t("chat.new", project=project, note=note))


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
