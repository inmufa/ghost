from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ghost import ledger, runner
from ghost.bot.formatting import esc
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="tasks")
TASK_COUNT = 12


@router.message(Command("tasks"))
async def show_tasks(message: Message, paths: StatePaths) -> None:
    rows = ledger.recent(paths, TASK_COUNT)
    if not rows:
        await message.answer(t("tasks.none"))
        return
    lines = [
        t(
            "tasks.line",
            key=task.key,
            status=t(f"status.{task.status}"),
            project=esc(task.project),
            kind=esc(task.kind),
            summary=esc(task.summary),
        )
        for task in reversed(rows)
    ]
    await message.answer(t("tasks.head", lines="\n".join(lines)))


@router.message(Command("retry"))
async def retry(message: Message, command: CommandObject, paths: StatePaths) -> None:
    if not command.args:
        await message.answer(t("retry.usage"))
        return
    task = ledger.get(paths, command.args.strip())
    if task is None:
        await message.answer(t("retry.unknown"))
        return
    project = None if task.project == "general" else task.project
    runner.launch(paths, task.payload, project)
    await message.answer(t("retry.started", key=task.key, project=esc(task.project)))
