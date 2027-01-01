"""Acting on one session or all of them: stop, send, queue, overview."""

from aiogram import Bot

from ghost import chat, control, inbox, saved, slots
from ghost.bot import topics
from ghost.bot.stack import flush
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project
from ghost.sending import busy


def targets(paths: StatePaths, project: str) -> list[StatePaths]:
    """One session when a project is named, else every session."""
    if project:
        return [slots.scoped(paths, slots.name_of(project))]
    return [paths.at(slot) for slot in slots.names(paths)]


def stop(paths: StatePaths, project: str = "") -> control.StopResult:
    killed, cancelled = False, 0
    scopes = targets(paths, project)
    if not project:
        scopes.insert(0, paths)
    for sp in scopes:
        result = control.stop(sp)
        killed = killed or result.killed
        cancelled += result.cancelled
    return control.StopResult(killed=killed, cancelled=cancelled)


async def send_one(bot: Bot, sp: StatePaths) -> str:
    """Run a session's stack: now if idle, else right after its current command."""
    if not control.stacked(sp):
        if inbox.waiting(sp) and control.interrupt_active(sp):
            return t("send.cut_in")
        return ""
    if not busy(sp):
        await flush(bot, sp)
        return t("send.started")
    if control.interrupt_active(sp):
        return t("send.after_step")
    return t("send.behind")


async def send(bot: Bot, paths: StatePaths, project: str = "") -> str:
    replies = [
        t("session.line", slot=sp.slot, text=text)
        for sp in targets(paths, project)
        if (text := await send_one(bot, sp))
    ]
    return "\n".join(replies) or t("send.empty")


def queue_lines(paths: StatePaths, preview: int) -> list[str]:
    lines = []
    for slot in slots.names(paths):
        sp = paths.at(slot)
        entries = control.peek_stack(sp)
        live = inbox.waiting(sp)
        if not entries and not live:
            continue
        lines.append(t("queue.slot", slot=slot, count=len(entries), live=live))
        lines += [
            t("queue.line", text=e["text"].replace("\n", " ")[:preview])
            for e in entries
        ]
    return lines


def clear(paths: StatePaths, project: str = "") -> int:
    return sum(control.clear_stack(sp) for sp in targets(paths, project))


def overview(paths: StatePaths, projects: dict[str, Project]) -> list[dict]:
    """Every owner session with its state, for /sessions."""
    running = slots.running(paths)
    threads = chat.threads(paths)
    tasks = saved.load(paths)
    names = {slots.GENERAL, *projects, *tasks}
    names -= {item.slug for item in tasks.values() if item.archived}
    found = []
    for slot in sorted(names):
        sp = paths.at(slot)
        if slot in running:
            state = "running"
        elif control.stacked(sp) or control.queued_runs(sp):
            state = "queued"
        else:
            state = "warm" if slot in threads else "idle"
        found.append({"slot": slot, "state": state, "link": topics.link(paths, slot)})
    return found
