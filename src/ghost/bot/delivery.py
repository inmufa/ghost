import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest

from ghost import outbox, pending
from ghost.bot.formatting import esc, to_html
from ghost.bot.keyboards import approval_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

log = logging.getLogger(__name__)
IDLE_SECONDS = 1
RETRY_SECONDS = 15


async def send_report(bot: Bot, chat_id: int, part: str) -> None:
    try:
        await bot.send_message(chat_id, to_html(part))
    except TelegramBadRequest:
        await bot.send_message(chat_id, part, parse_mode=None)


async def deliver_outbox(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for file in outbox.waiting(paths):
        text = file.read_text().strip()
        for part in outbox.chunks(text) if text else []:
            await send_report(bot, settings.REPORT_CHAT_ID, part)
        file.unlink()


async def announce_pending(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    for draft in pending.unannounced(paths):
        await bot.send_message(
            settings.REPORT_CHAT_ID,
            t("draft", key=esc(draft.key), text=esc(draft.text)),
            reply_markup=approval_keyboard(draft.key),
        )
        pending.mark_announced(paths, draft.key)


async def delivery_loop(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    while True:
        delay = IDLE_SECONDS
        try:
            await deliver_outbox(bot, settings, paths)
            await announce_pending(bot, settings, paths)
        except (TelegramAPIError, OSError) as error:
            log.warning("delivery failed, retrying: %s", error)
            delay = RETRY_SECONDS
        await asyncio.sleep(delay)
