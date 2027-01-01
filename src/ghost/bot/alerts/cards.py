"""Alerts with buttons of their own: a plan, a limit and a follow-up."""

import json

from aiogram import Bot

from ghost import accounts, files, followups, hold, plans, slots, talk
from ghost.app.view.tasks import id_of
from ghost.bot.alerts.buttons import with_open
from ghost.bot.formatting import esc
from ghost.bot.keyboards import account_keyboard, followup_keyboard, plan_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings
from ghost.watcher import notice

PLAN_LINES = 350
TEAM = "team_batch"
SHORT_LINE = 100
SHORT_LINES = 3


async def release_held(_bot: Bot, settings: Settings, paths: StatePaths) -> None:
    hold.release(paths, accounts.active(paths, settings.ACCOUNTS))


async def announce_plans(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """The lines that were spotted; the whole plan is read in the app."""
    for plan in plans.unannounced(paths):
        slot = slots.name_of(plan.project)
        talk.add(paths, slot, "ghost", plan.text)
        spotted = esc(notice.lines(plan.items)[:PLAN_LINES])
        head = t("plan.head", project=esc(plan.project), lines=spotted)
        keyboard = with_open(settings, plan_keyboard(plan.key), id_of(slot))
        await bot.send_message(settings.REPORT_CHAT_ID, head, reply_markup=keyboard)
        plans.mark_announced(paths, plan.key)


async def announce_limits(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    current = accounts.active(paths, settings.ACCOUNTS)
    others = [name for name in settings.ACCOUNTS if name != current]
    told: set[str] = set()
    for file in sorted(paths.limited.glob("*.json")):
        hit = json.loads(file.read_text())
        if hit.get("announced"):
            told.add(hit["text"])
            continue
        if hit.get("kind") == TEAM and hit["text"] in told:
            files.write_json(file, {**hit, "announced": True})
            continue
        told.add(hit["text"])
        task = id_of(slots.name_of(hit.get("project")))
        keyboard = account_keyboard(others, key=hit["key"])
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("limit.hit", account=esc(current), text=esc(hit["text"][:500])),
            reply_markup=with_open(settings, keyboard, task),
        )
        files.write_json(file, {**hit, "announced": True})


async def announce_followups(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for name, data in followups.unannounced(paths):
        slot, items = slots.name_of(data.get("project")), data["items"]
        full = "\n".join(f"{i.get('from', '')}: {i['text']}" for i in items)
        talk.add(paths, slot, "ghost", full)
        lines = "\n".join(
            t(
                "followup.line",
                sender=esc(i.get("from", "")),
                text=esc(i["text"][:SHORT_LINE]),
            )
            for i in items[-SHORT_LINES:]
        )
        keyboard = with_open(settings, followup_keyboard(name), id_of(slot))
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("followup.head", ask=esc(data["ask"][:120]), lines=lines),
            reply_markup=keyboard,
        )
        followups.mark_announced(paths, name)
