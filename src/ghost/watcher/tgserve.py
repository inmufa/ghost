import asyncio
import logging

from telethon import TelegramClient
from telethon.errors import RPCError

from ghost import chat_lookup, tg_bridge
from ghost.paths import StatePaths

log = logging.getLogger(__name__)
IDLE_SECONDS = 1
SNIPPET = 1500


def _who(message) -> str:
    sender = message.sender
    parts = (getattr(sender, "first_name", ""), getattr(sender, "last_name", ""))
    return " ".join(part for part in parts if part) or "?"


def _buttons(message) -> list[list[str]]:
    """Inline and reply-keyboard buttons as rows of labels."""
    return [[button.text for button in row] for row in message.buttons or []]


def _row(message) -> dict:
    row = {
        "id": message.id,
        "date": message.date.isoformat() if message.date else "",
        "from": _who(message),
        "reply_to": message.reply_to_msg_id,
        "text": (message.message or "")[:SNIPPET],
        "media": message.file.mime_type if message.file else "",
    }
    if buttons := _buttons(message):
        row["buttons"] = buttons
    return row


async def _chats(client: TelegramClient, query: str) -> dict:
    dialogs = [
        (
            dialog.name or "",
            dialog.id,
            "group" if dialog.is_group else "channel" if dialog.is_channel else "dm",
        )
        async for dialog in client.iter_dialogs()
    ]
    found = chat_lookup.match(dialogs, query)
    return {"chats": [{"name": n, "id": i, "kind": k} for n, i, k in found]}


async def handle(client: TelegramClient, request: dict) -> dict:
    op = request.get("op")
    limit = tg_bridge.clamp(int(request.get("limit", tg_bridge.DEFAULT_LIMIT)))
    if op == "chats":
        return await _chats(client, str(request.get("query", "")))
    if op == "history":
        messages = await client.get_messages(int(request["chat"]), limit=limit)
        return {"messages": [_row(m) for m in reversed(messages)]}
    if op == "search":
        messages = await client.get_messages(
            int(request["chat"]), limit=limit, search=str(request["text"])
        )
        return {"messages": [_row(m) for m in reversed(messages)]}
    if op in tg_bridge.WRITE_OPS:
        return await _write(client, op, request)
    return {"error": f"unknown op {op}"}


async def _write(client: TelegramClient, op: str, request: dict) -> dict:
    chat = int(request["chat"])
    if op == "send":
        sent = await client.send_message(
            chat,
            str(request.get("text", "")),
            reply_to=int(request.get("reply_to") or 0) or None,
            file=str(request.get("file") or "") or None,
        )
        result = {"sent": sent.id}
    elif op == "edit":
        await client.edit_message(chat, int(request["message"]), str(request["text"]))
        result = {"edited": int(request["message"])}
    else:
        await client.delete_messages(chat, [int(request["message"])])
        result = {"deleted": int(request["message"])}
    log.info("tg write %s chat=%s %s", op, chat, result)
    return result


async def serve_loop(client: TelegramClient, paths: StatePaths) -> None:
    while True:
        for key, request in tg_bridge.take(paths):
            try:
                payload = await handle(client, request)
            except (RPCError, OSError, ValueError, KeyError, TypeError) as error:
                log.warning("tg request failed: %s", error)
                payload = {"error": f"{type(error).__name__}: {error}"}
            tg_bridge.reply(paths, key, payload)
        await asyncio.sleep(IDLE_SECONDS)
