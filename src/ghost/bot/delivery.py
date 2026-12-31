import asyncio
import json
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup

from ghost import (
    accounts,
    digest,
    files,
    followups,
    hold,
    ledger,
    mirror,
    offers,
    outbox,
    pending,
    plans,
    pushes,
    questions,
    reminders,
    slots,
    suggestions,
)
from ghost.bot import heard, layout, topics
from ghost.bot.formatting import esc, to_html
from ghost.bot.keyboards import (
    account_keyboard,
    allow_keyboard,
    approval_keyboard,
    followup_keyboard,
    plan_keyboard,
    push_keyboard,
    question_keyboard,
    suggestion_keyboard,
)
from ghost.bot.layout import Part
from ghost.bot.limitline import footer
from ghost.bot.progress import FINAL, clear, track
from ghost.bot.stack import flush_if_idle
from ghost.bot.supervise import alert
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings
from ghost.watcher import notice

log = logging.getLogger(__name__)
IDLE_SECONDS = 1
BUTTON_WIDTH = 32
RETRY_SECONDS = 15
PLAN_LIMIT = 3500
TEAM = "team_batch"


async def send_report(  # noqa: PLR0913
    bot: Bot,
    paths: StatePaths,
    chat_id: int,
    slot: str,
    part: Part,
    *,
    reply_to: int | None = None,
    closing: bool = False,
    silent: bool = False,
    markup: InlineKeyboardMarkup | None = None,
) -> int:
    extra = {"reply_parameters": topics.anchor(reply_to), "reply_markup": markup}
    if silent:
        extra["disable_notification"] = True
    tail = footer(slot) if closing else ""
    try:
        sent = await topics.post(bot, paths, chat_id, slot, part.html + tail, **extra)
    except TelegramBadRequest:
        sent = await topics.post(
            bot, paths, chat_id, slot, part.plain, parse_mode=None, **extra
        )
    return sent.message_id


async def deliver_outbox(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for file in outbox.waiting(paths):
        text = file.read_text().strip()
        reply_to = outbox.reply_of(file)
        slot = outbox.slot_of(file)
        parts = layout.parts(text) if text else []
        done = outbox.sent_parts(file)
        notes = []
        if run := outbox.run_of(file):
            await clear(bot, paths, run)
            notes = heard.of(paths, run)
        merged = heard.quoted(parts[0], notes) if parts and not done else None
        if merged:
            parts[0] = merged
        branches = pushes.waiting(paths, slot) if slot else []
        for index, part in enumerate(parts):
            if index < done:
                continue
            last = index == len(parts) - 1
            sent = await send_report(
                bot,
                paths,
                settings.REPORT_CHAT_ID,
                slot,
                part,
                reply_to=reply_to if index == 0 else None,
                closing=last,
                markup=push_keyboard(slot, branches) if last and branches else None,
            )
            if slot:
                slots.link(paths, sent, slot)
            outbox.mark_sent(file, index + 1)
        if merged:
            await heard.clear(bot, paths, run, notes)
        outbox.drop(file)


async def announce_started(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Runs sent from the orchestrator or the terminal show up in their topic."""
    for file in sorted(paths.started.glob("*.json")):
        payload = json.loads(file.read_text())
        file.unlink()
        task = ledger.get(paths, file.stem)
        if task is None or task.status in FINAL:
            continue
        slot = slots.name_of(payload.get("project"))
        text = t("started", text=esc(str(payload.get("text", ""))[:PLAN_LIMIT]))
        await topics.post(bot, paths, settings.REPORT_CHAT_ID, slot, text)
        sent = await topics.post(
            bot, paths, settings.REPORT_CHAT_ID, slot, t("progress.queued")
        )
        track(bot, sent, slots.scoped(paths, slot), file.stem)


async def announce_suggested(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Work the main chat proposes, with a Start button, in the task's topic."""
    for item in suggestions.unannounced(paths):
        text = t("suggest.head", text=esc(item["payload"]["text"][:PLAN_LIMIT]))
        await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            item["task"],
            text,
            reply_markup=suggestion_keyboard(item["task"], item["key"]),
        )
        suggestions.mark_announced(paths, item)


async def announce_refused(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Steps a task was refused, in full, with an Allow button."""
    for item in offers.unannounced(paths.refused):
        listed = "\n".join(
            f"<pre>{esc(mirror.redact(step['text']))}</pre>"
            for step in item["payload"]["steps"]
        )
        await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            item["task"],
            t("allow.head", steps=listed),
            reply_markup=allow_keyboard(item["task"], item["key"]),
        )
        offers.mark_announced(paths.refused, item)


async def release_held(_bot: Bot, settings: Settings, paths: StatePaths) -> None:
    hold.release(paths, accounts.active(paths, settings.ACCOUNTS))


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
        body = layout.fold(plan.text[:PLAN_LIMIT])
        slot = slots.name_of(plan.project)
        sent = await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            slot,
            f"{head}\n\n{body}",
            reply_markup=plan_keyboard(plan.key),
        )
        slots.link(paths, sent.message_id, slot)
        plans.mark_announced(paths, plan.key)


async def announce_questions(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for question in questions.unannounced(paths):
        options = question.options
        if long := any(len(option) > BUTTON_WIDTH for option in options):
            options = [str(number) for number in range(1, len(options) + 1)]
        listed = "\n".join(
            f"{number}. {option}" for number, option in enumerate(question.options, 1)
        )
        text = f"{question.text}\n\n{listed}" if long else question.text
        head = t("ask.head", project=esc(question.project), question=esc(text))
        await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            slots.name_of(question.project),
            to_html(head),
            reply_markup=question_keyboard(question.key, options),
        )
        questions.mark_announced(paths, question.key)


async def announce_limits(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    current = accounts.active(paths, settings.ACCOUNTS)
    others = [name for name in settings.ACCOUNTS if name != current]
    told: set[str] = set()
    for file in sorted(paths.limited.glob("*.json")):
        hit = json.loads(file.read_text())
        if hit.get("announced"):
            told.add(hit["text"])
            continue
        await clear(bot, paths, hit["key"])
        if hit.get("kind") == TEAM and hit["text"] in told:
            files.write_json(file, {**hit, "announced": True})
            continue
        told.add(hit["text"])
        await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            slots.name_of(hit.get("project")),
            t("limit.hit", account=esc(current), text=esc(hit["text"][:500])),
            reply_markup=account_keyboard(others, key=hit["key"]),
        )
        files.write_json(file, {**hit, "announced": True})


async def announce_followups(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for name, data in followups.unannounced(paths):
        lines = "\n".join(
            t("followup.line", sender=esc(i.get("from", "")), text=esc(i["text"][:300]))
            for i in data["items"]
        )
        await topics.post(
            bot,
            paths,
            settings.REPORT_CHAT_ID,
            slots.name_of(data.get("project")),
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
    topics.take_remote,
    topics.sync,
    announce_suggested,
    release_held,
    announce_started,
    deliver_outbox,
    announce_refused,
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
