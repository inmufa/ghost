"""Background loops must never die silently: log, tell the owner, restart."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from ghost.bot.alerts.buttons import open_keyboard
from ghost.bot.formatting import esc
from ghost.locales import t
from ghost.settings import Settings

log = logging.getLogger(__name__)
RESTART_SECONDS = 10
ALERT_EVERY = 60 * 60
_alerted: dict[str, float] = {}


async def alert(bot: Bot, settings: Settings, name: str, error: BaseException) -> None:
    log.error("%s crashed", name, exc_info=error)
    now = time.time()
    if now - _alerted.get(name, 0) < ALERT_EVERY:
        return
    _alerted[name] = now
    text = t("loop.crashed", name=esc(name), error=esc(repr(error)[:300]))
    try:
        keyboard = None if settings.has_chat else open_keyboard(settings)
        await bot.send_message(settings.REPORT_CHAT_ID, text, reply_markup=keyboard)
    except (TelegramAPIError, OSError):
        log.warning("could not alert the owner about %s", name)


async def supervise(
    name: str, loop: Callable[[], Awaitable[None]], bot: Bot, settings: Settings
) -> None:
    while True:
        try:
            await loop()
        except asyncio.CancelledError:
            raise
        except Exception as error:  # noqa: BLE001
            await alert(bot, settings, name, error)
            await asyncio.sleep(RESTART_SECONDS)
        else:
            return
