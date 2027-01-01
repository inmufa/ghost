"""Every second: send what is ready, in the order of the steps."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from ghost import digest, outbox, reminders
from ghost.bot import delivery
from ghost.bot.alerts import steps as alerts
from ghost.bot.supervise import alert
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

log = logging.getLogger(__name__)
IDLE_SECONDS = 1
RETRY_SECONDS = 15
Step = Callable[[Bot, Settings, StatePaths], Awaitable[None]]


def fire_timers(paths: StatePaths) -> None:
    for row in reminders.pop_due(paths):
        outbox.put(paths, t("reminder.fire", text=row["text"]))
    digest.tick(paths)


async def delivery_loop(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    steps = delivery.STEPS if settings.has_chat else alerts.STEPS
    while True:
        delay = IDLE_SECONDS
        try:
            fire_timers(paths)
        except OSError:
            log.exception("timers failed")
        for step in steps:
            try:
                await step(bot, settings, paths)
            except (TelegramAPIError, OSError) as error:
                log.warning("delivery failed, retrying: %s", error)
                delay = RETRY_SECONDS
            except Exception as error:  # noqa: BLE001
                await alert(bot, settings, step.__name__, error)
                delay = RETRY_SECONDS
        await asyncio.sleep(delay)
