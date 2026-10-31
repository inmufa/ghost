from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from ghost import chat_lookup, control, outbox, pending
from ghost.bot.formatting import esc
from ghost.bot.keyboards import approval_keyboard, control_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, all_aliases

router = Router(name="commands")


@router.message(CommandStart())
@router.message(Command("help"))
async def start(message: Message, registry: ProjectRegistry) -> None:
    aliases = ", ".join(f"<code>{esc(a)}</code>" for a in all_aliases(registry.get()))
    await message.answer(t("help", projects=aliases))


@router.message(Command("status"))
async def status(
    message: Message, paths: StatePaths, registry: ProjectRegistry
) -> None:
    paused = control.is_paused(paths)
    active = control.active_project(paths)
    worker = t("status.running", project=esc(active)) if active else t("status.idle")
    await message.answer(
        t(
            "status",
            worker=worker,
            paused=t("yes" if paused else "no"),
            queued=len(list(paths.runs.glob("*.json"))),
            reports=len(outbox.waiting(paths)),
            drafts=len(pending.drafts(paths)),
            projects=esc(", ".join(registry.get())),
        ),
        reply_markup=control_keyboard(paused=paused),
    )


@router.message(Command("projects"))
async def show_projects(message: Message, registry: ProjectRegistry) -> None:
    projects = registry.get()
    lines = [
        t(
            "projects.line",
            name=esc(project.name),
            aliases=esc(", ".join(sorted(project.aliases))),
            chats=len(project.groups) + len(project.dms),
            repo=esc(project.repo),
        )
        for project in projects.values()
    ]
    await message.answer(t("projects.list", lines="\n".join(lines)))


@router.message(Command("chats"))
async def find_chats(
    message: Message, command: CommandObject, paths: StatePaths
) -> None:
    query = (command.args or "").strip()
    if not query:
        await message.answer(t("chats.usage"))
        return
    chat_lookup.ask(paths, query)
    await message.answer(t("chats.asked", query=esc(query)))


@router.message(Command("pending"))
async def show_pending(message: Message, paths: StatePaths) -> None:
    drafts = pending.drafts(paths)
    if not drafts:
        await message.answer(t("pending.none"))
        return
    for draft in drafts:
        await message.answer(
            t("draft", key=esc(draft.key), text=esc(draft.text)),
            reply_markup=approval_keyboard(draft.key),
        )
