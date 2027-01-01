"""Removes the old topics once the app has replaced them. Only lists unless told."""

import asyncio

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

from ghost import saved
from ghost.paths import StatePaths
from ghost.settings import BotSettings


def _with_topics(paths: StatePaths) -> list[saved.Saved]:
    return [item for item in saved.load(paths).values() if item.topic]


async def _delete(
    settings: BotSettings, paths: StatePaths, items: list[saved.Saved]
) -> list[str]:
    failed = []
    async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
        for item in items:
            try:
                await bot.delete_forum_topic(settings.REPORT_CHAT_ID, item.topic)
            except TelegramBadRequest as error:
                failed.append(f"{item.slug}: {error.message}")
                continue
            saved.update(paths, item.slug, topic=0)
    return failed


def run(settings: BotSettings, paths: StatePaths, *, delete: bool) -> str:
    items = _with_topics(paths)
    if not items:
        return "there are no topics"
    listed = "\\n".join(f"- {item.title} ({item.slug})" for item in items)
    if not delete:
        return (
            f"{len(items)} topics would go, with every message in them:\\n{listed}\\n"
            "nothing was deleted; add --delete once the owner said the app works"
        )
    if not settings.APP_URL:
        msg = "set APP_URL first: without the app the topics are the only copy"
        raise ValueError(msg)
    failed = asyncio.run(_delete(settings, paths, items))
    done = f"{len(items) - len(failed)} of {len(items)} topics deleted"
    return "\\n".join([done, *failed])
