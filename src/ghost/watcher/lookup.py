import asyncio
import logging

from telethon import TelegramClient
from telethon.errors import RPCError

from ghost import chat_lookup, outbox
from ghost.locales import t
from ghost.paths import StatePaths

log = logging.getLogger(__name__)
IDLE_SECONDS = 1


def _kind(dialog) -> str:
    if dialog.is_group:
        return "group"
    return "channel" if dialog.is_channel else "dm"


async def answer(client: TelegramClient, paths: StatePaths, query: str) -> None:
    dialogs = [
        (dialog.name or "", dialog.id, _kind(dialog))
        async for dialog in client.iter_dialogs()
    ]
    found = chat_lookup.match(dialogs, query)
    if not found:
        outbox.put(paths, t("chats.none", query=query))
        return
    lines = "\n".join(
        t("chats.line", name=name, id=chat_id, kind=kind)
        for name, chat_id, kind in found
    )
    outbox.put(paths, t("chats.result", query=query, lines=lines))


async def lookup_loop(client: TelegramClient, paths: StatePaths) -> None:
    while True:
        try:
            for query in chat_lookup.take(paths):
                await answer(client, paths, query)
        except (RPCError, OSError) as error:
            log.warning("chat lookup failed: %s", error)
        await asyncio.sleep(IDLE_SECONDS)
