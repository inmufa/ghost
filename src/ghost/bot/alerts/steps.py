"""What the bot still says once the owner talks in the app: short, with Open."""

import json
from pathlib import Path

from aiogram import Bot

from ghost import (
    chat,
    control,
    files,
    live,
    mirror,
    outbox,
    pushes,
    saved,
    slots,
    talk,
    transcripts,
)
from ghost.adopt import adopt
from ghost.app.view import needs
from ghost.app.view.tasks import id_of, slot_of
from ghost.bot import layout
from ghost.bot.alerts.buttons import open_keyboard
from ghost.bot.alerts.cards import (
    announce_followups,
    announce_limits,
    announce_plans,
    release_held,
)
from ghost.bot.formatting import esc, to_html
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.sending import busy, start_stack
from ghost.settings import Settings

HEAD = 200
TOLD_ON_ITS_OWN = frozenset({"device", "plan", "followup", "limit"})


def _head(text: str) -> str:
    """The first lines of an answer, without what looks like a key."""
    line = " ".join(mirror.redact(text).split())
    return line if len(line) <= HEAD else line[: HEAD - 1].rstrip() + "…"


def _name(paths: StatePaths, slot: str) -> str:
    item = saved.get(paths, slot.removesuffix(saved.TEAM_SUFFIX))
    return item.title if item else "Ghost"


async def _alert(bot: Bot, settings: Settings, task: str, text: str) -> None:
    keyboard = open_keyboard(settings, task)
    await bot.send_message(settings.REPORT_CHAT_ID, text, reply_markup=keyboard)


async def take_remote(_bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Sessions used through Remote Control become tasks."""
    known = chat.session_ids(paths)
    for session in live.remote_sessions(paths):
        if session in known:
            continue
        for account, directory in settings.ACCOUNTS.items():
            if transcripts.find(directory, session) and live.claim_remote(
                paths, session
            ):
                adopt(paths, directory, account, session)
                break


async def keep_projects(_bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for project in load_projects(settings.projects_file).values():
        saved.ensure(paths, project)


async def alert_answers(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """An answer is read in the app; a notice of no task goes to the main chat there."""
    for file in outbox.waiting(paths):
        slot, text = outbox.slot_of(file), outbox.text_of(file)
        if text and not slot:
            slot = saved.GENERAL
            talk.add(paths, slot, "ghost", text)
        if text:
            point = to_html(_head(layout.split(text)[0]))
            told = t("alert.answer", task=esc(_name(paths, slot)), text=point)
            if pushes.waiting(paths, slot):
                told += t("alert.push")
            task = id_of(slot.removesuffix(saved.TEAM_SUFFIX))
            await _alert(bot, settings, task, told)
        outbox.drop(file)


def _told_file(paths: StatePaths) -> Path:
    return paths.root / "alerted.json"


def _told(paths: StatePaths) -> list[str]:
    try:
        return json.loads(_told_file(paths).read_text())
    except (OSError, ValueError):
        return []


async def alert_needs(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Each thing that waits for the owner is told once."""
    found = [
        need
        for need in needs.quick(paths, settings.projects_file)
        if need["kind"] not in TOLD_ON_ITS_OWN
    ]
    before = _told(paths)
    told = [need["id"] for need in found if need["id"] in before]
    for need in found:
        if need["id"] in told:
            continue
        text = t(
            f"alert.{need['kind']}",
            task=esc(_name(paths, slot_of(need["task"]))),
            title=esc(_head(need["title"])),
        )
        await _alert(bot, settings, need["task"], text)
        told.append(need["id"])
        files.write_json(_told_file(paths), told)
    if told != before:
        files.write_json(_told_file(paths), told)


async def start_waiting(_bot: Bot, _settings: Settings, paths: StatePaths) -> None:
    for file in paths.started.glob("*.json"):
        file.unlink(missing_ok=True)
    for slot in slots.names(paths):
        sp = paths.at(slot)
        if control.stacked(sp) and not busy(sp):
            start_stack(sp)


STEPS = (
    take_remote,
    keep_projects,
    release_held,
    alert_answers,
    alert_needs,
    start_waiting,
    announce_plans,
    announce_limits,
    announce_followups,
)
