from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import chat, control, inbox, models, runner
from ghost.bot.callbacks import ControlCb, EffortCb, ModelCb, QueueCb
from ghost.bot.formatting import esc
from ghost.bot.keyboards import control_keyboard, model_keyboard, queue_keyboard
from ghost.bot.progress import track
from ghost.bot.stack import busy, drop_notice, flush
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="controls")
PREVIEW = 120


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


async def send_now(bot: Bot, paths: StatePaths) -> str:
    """Run the stack: now if idle, else right after the current command ends."""
    if not control.stacked(paths):
        if inbox.waiting(paths) and control.interrupt_active(paths):
            return t("send.cut_in")
        return t("send.empty")
    if not busy(paths):
        await flush(bot, paths)
        return ""
    if control.interrupt_active(paths):
        return t("send.after_step")
    return t("send.behind")


@router.message(Command("send"))
async def send_stacked(message: Message, bot: Bot, paths: StatePaths) -> None:
    if text := await send_now(bot, paths):
        await message.answer(text)


@router.message(Command("queue"))
async def show_queue(message: Message, paths: StatePaths) -> None:
    entries = control.peek_stack(paths)
    live = inbox.waiting(paths)
    if not entries and not live:
        await message.answer(t("queue.empty"))
        return
    lines = [
        t("queue.line", text=esc(e["text"].replace("\n", " ")[:PREVIEW]))
        for e in entries
    ]
    body = t("queue.head", count=len(entries), live=live, lines="\n".join(lines))
    await message.answer(body, reply_markup=queue_keyboard() if entries else None)


@router.callback_query(QueueCb.filter())
async def queue_action(
    query: CallbackQuery, callback_data: QueueCb, bot: Bot, paths: StatePaths
) -> None:
    if callback_data.action == "drop":
        text = t("queue.dropped", count=control.clear_stack(paths))
        await drop_notice(bot, paths)
    else:
        text = await send_now(bot, paths) or t("send.started")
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
