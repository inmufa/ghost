"""One Telegram topic per task inside the private chat with the bot."""

import html
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import Message, ReplyParameters

from ghost import chat, live, saved, transcripts
from ghost.adopt import adopt
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import Settings

log = logging.getLogger(__name__)
NAME_LIMIT = 120


async def setup(bot: Bot, paths: StatePaths, *, wanted: bool = True) -> None:
    """Turn topics on; users may not create them, or clients hide the main input.

    When they are not wanted, the ones that exist are left alone and not written to.
    """
    me = await bot.get_me()
    paths.bot_name.write_text(me.username or "")
    paths.topics_on.unlink(missing_ok=True)
    paths.topics_off.unlink(missing_ok=True)
    if not wanted:
        paths.topics_off.touch()
        return
    try:
        await bot.set_my_settings(
            has_topics_enabled=True,
            allows_users_to_create_topics=False,
            has_topic_sidebar=True,
        )
    except TelegramAPIError as error:
        log.warning("topics are not available: %s", error)
    if (await bot.get_me()).has_topics_enabled:
        paths.topics_on.touch()


def of(paths: StatePaths, slot: str) -> int | None:
    if paths.topics_off.exists():
        return None
    item = saved.get(paths, slot) if slot else None
    return (item.topic or None) if item else None


def of_message(message: Message) -> int | None:
    return getattr(message, "message_thread_id", None)


def slug_of(paths: StatePaths, message: Message) -> str:
    """The task whose topic the message is in, or empty in the main chat."""
    return saved.by_topic(paths, of_message(message))


def link(paths: StatePaths, slot: str) -> str:
    """A link that opens the task's topic, or empty when it has none."""
    topic = of(paths, slot)
    name = paths.bot_name.read_text().strip() if paths.bot_name.exists() else ""
    return f"https://t.me/{name}/{topic}" if topic and name else ""


async def sync(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """One topic per project and open task; a closed task loses its topic."""
    for project in load_projects(settings.projects_file).values():
        saved.ensure(paths, project)
    if not paths.topics_on.exists():
        return
    for item in saved.load(paths).values():
        if item.archived and item.topic:
            await _remove(bot, settings, paths, item)
        if item.archived:
            continue
        if item.topic:
            if item.renamed:
                await _rename(bot, settings, paths, item)
            continue
        topic = await bot.create_forum_topic(
            settings.REPORT_CHAT_ID, item.title[:NAME_LIMIT]
        )
        saved.update(paths, item.slug, topic=topic.message_thread_id)
        await greet(bot, settings, paths, item.slug)


async def take_remote(_bot: Bot, settings: Settings, paths: StatePaths) -> None:
    """Sessions used through Remote Control become tasks, so they get a topic."""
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


async def _remove(
    bot: Bot, settings: Settings, paths: StatePaths, item: saved.Saved
) -> None:
    try:
        await bot.delete_forum_topic(settings.REPORT_CHAT_ID, item.topic)
    except TelegramBadRequest as error:
        log.warning("topic of %s was not removed: %s", item.slug, error)
    saved.update(paths, item.slug, topic=0)


async def greet(bot: Bot, settings: Settings, paths: StatePaths, slug: str) -> None:
    """Telegram lists a topic only once it has a message."""
    linked = any(
        live.is_linked(paths, session)
        for session in chat.entry(paths, slug).get("sessions", {}).values()
    )
    item = saved.get(paths, slug)
    text = t(
        "topic.linked" if linked else "topic.ready",
        title=html.escape(item.title),
        folder=html.escape(item.repo.replace(str(Path.home()), "~")),
    )
    await post(bot, paths, settings.REPORT_CHAT_ID, slug, text)


async def _rename(
    bot: Bot, settings: Settings, paths: StatePaths, item: saved.Saved
) -> None:
    try:
        await bot.edit_forum_topic(
            settings.REPORT_CHAT_ID, item.topic, name=item.title[:NAME_LIMIT]
        )
    except TelegramBadRequest as error:
        log.warning("topic of %s was not renamed: %s", item.slug, error)
    saved.update(paths, item.slug, renamed=False)


async def post(
    bot: Bot, paths: StatePaths, chat_id: int, slot: str, text: str, **extra: object
) -> Message:
    """Send into the task's topic; a topic the owner deleted is made again later."""
    topic = of(paths, slot)
    if not topic:
        return await bot.send_message(chat_id, text, **extra)
    try:
        return await bot.send_message(chat_id, text, message_thread_id=topic, **extra)
    except TelegramBadRequest as error:
        if "thread not found" not in str(error).lower():
            raise
        saved.update(paths, slot.removesuffix(saved.TEAM_SUFFIX), topic=0)
        return await bot.send_message(chat_id, text, **extra)


def anchor(message_id: int | None) -> ReplyParameters | None:
    if not message_id:
        return None
    return ReplyParameters(message_id=message_id, allow_sending_without_reply=True)
