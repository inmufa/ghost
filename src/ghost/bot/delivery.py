import asyncio
import json
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import ReplyParameters

from ghost import (
    accounts,
    digest,
    followups,
    outbox,
    pending,
    plans,
    questions,
    reminders,
    slots,
)
from ghost.bot.formatting import esc, to_html
from ghost.bot.keyboards import (
    account_keyboard,
    approval_keyboard,
    followup_keyboard,
    plan_keyboard,
    question_keyboard,
)
from ghost.bot.limitline import footer
from ghost.bot.stack import flush_if_idle
from ghost.bot.supervise import alert
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings
from ghost.watcher import notice

log = logging.getLogger(__name__)
IDLE_SECONDS = 1
RETRY_SECONDS = 15
PLAN_LIMIT = 3500


async def send_report(
    bot: Bot,
    chat_id: int,
    part: str,
    reply_to: int | None = None,
    closing: bool = False,
    slot: str = "",
) -> int:
    anchor = (
        ReplyParameters(message_id=reply_to, allow_sending_without_reply=True)
        if reply_to
        else None
    )
    tail = footer(slot) if closing else ""
    try:
        sent = await bot.send_message(
            chat_id, to_html(part) + tail, reply_parameters=anchor
        )
    except TelegramBadRequest:
        sent = await bot.send_message(
            chat_id, part, parse_mode=None, reply_parameters=anchor
        )
    return sent.message_id


async def deliver_outbox(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for file in outbox.waiting(paths):
        text = file.read_text().strip()
        reply_to = outbox.reply_of(file)
        slot = outbox.slot_of(file)
        parts = outbox.chunks(text) if text else []
        for index, part in enumerate(parts):
            anchor = reply_to if index == 0 else None
            last = index == len(parts) - 1
            sent = await send_report(
                bot, settings.REPORT_CHAT_ID, part, anchor, last, slot
            )
            if slot:
                slots.link(paths, sent, slot)
        file.unlink()
        for side in (".reply", ".slot"):
            file.with_suffix(side).unlink(missing_ok=True)


async def announce_pending(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for draft in pending.unannounced(paths):
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("draft", key=esc(draft.key), text=esc(draft.text)),
            reply_markup=approval_keyboard(draft.key),
        )
        pending.mark_announced(paths, draft.key, draft.text)


async def announce_plans(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for plan in plans.unannounced(paths):
        spotted = esc(notice.lines(plan.items))
        head = t("plan.head", project=esc(plan.project), lines=spotted)
        body = to_html(plan.text[:PLAN_LIMIT])
        sent = await bot.send_message(
            settings.REPORT_CHAT_ID,
            f"{head}\n\n{body}",
            reply_markup=plan_keyboard(plan.key),
        )
        slots.link(paths, sent.message_id, slots.name_of(plan.project))
        plans.mark_announced(paths, plan.key)


async def announce_questions(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for question in questions.unannounced(paths):
        head = t("ask.head", project=esc(question.project), question=esc(question.text))
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            to_html(head),
            reply_markup=question_keyboard(question.key, question.options),
        )
        questions.mark_announced(paths, question.key)


async def announce_limits(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    current = accounts.active(paths, settings.ACCOUNTS)
    others = [name for name in settings.ACCOUNTS if name != current]
    for file in sorted(paths.limited.glob("*.json")):
        hit = json.loads(file.read_text())
        if hit.get("announced"):
            continue
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("limit.hit", account=esc(current), text=esc(hit["text"][:500])),
            reply_markup=account_keyboard(others, key=hit["key"]),
        )
        file.write_text(json.dumps({**hit, "announced": True}))


async def announce_followups(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for name, data in followups.unannounced(paths):
        lines = "\n".join(
            t("followup.line", sender=esc(i.get("from", "")), text=esc(i["text"][:300]))
            for i in data["items"]
        )
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("followup.head", ask=esc(data["ask"][:120]), lines=lines),
            reply_markup=followup_keyboard(name),
        )
        followups.mark_announced(paths, name)


def fire_timers(paths: StatePaths) -> None:
    for row in reminders.pop_due(paths):
        outbox.put(paths, t("reminder.fire", text=row["text"]))
    digest.tick(paths)


async def _flush(bot: Bot, _settings: Settings, paths: StatePaths) -> None:
    await flush_if_idle(bot, paths)


STEPS = (
    deliver_outbox,
    _flush,
    announce_pending,
    announce_plans,
    announce_questions,
    announce_limits,
    announce_followups,
)


async def delivery_loop(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    while True:
        delay = IDLE_SECONDS
        try:
            fire_timers(paths)
        except OSError:
            log.exception("timers failed")
        for step in STEPS:
            try:
                await step(bot, settings, paths)
            except (TelegramAPIError, OSError) as error:
                log.warning("delivery failed, retrying: %s", error)
                delay = RETRY_SECONDS
            except Exception as error:  # noqa: BLE001
                await alert(bot, settings, step.__name__, error)
                delay = RETRY_SECONDS
        await asyncio.sleep(delay)
