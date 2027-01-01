"""Files the owner adds to a message: saved first, named in the message after."""

import os
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import suppress
from pathlib import Path
from typing import Any, BinaryIO

from aiohttp import web

from ghost.app.context import CONTEXT, Context
from ghost.app.errors import INVALID, TOO_BIG, AppError
from ghost.locales import t

routes = web.RouteTableDef()
MAX_FILE = 25 * 1024 * 1024
MAX_FILES = 10
PIECE = 64 * 1024
NAME_LIMIT = 80
ENDING = re.compile(r"\.[A-Za-z0-9]{1,8}$")
SAVED = re.compile(r"app-[0-9a-f]{32}(?:\.[a-z0-9]{1,8})?")


def _clean(name: str) -> str:
    """A name for one line of text; it never becomes part of a path."""
    letters = "".join(letter if letter.isprintable() else " " for letter in name)
    return " ".join(letters.split())[-NAME_LIMIT:] or "file"


def _create(target: Path) -> BinaryIO:
    return os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")


async def _pieces(request: web.Request, limit: int, too_big: int) -> AsyncIterator:
    size = 0
    async for piece in request.content.iter_chunked(PIECE):
        size += len(piece)
        if size > limit:
            raise AppError(too_big)
        yield piece
    if not size:
        raise AppError(INVALID)


async def receive(request: web.Request, target: Path, limit: int, too_big: int) -> None:
    """Stream the body into a file only this user can read; a broken one is removed."""
    if (request.content_length or 0) > limit:
        raise AppError(too_big)
    try:
        with _create(target) as file:
            async for piece in _pieces(request, limit, too_big):
                file.write(piece)
    except BaseException:
        with suppress(OSError):
            os.unlink(target)  # noqa: PTH108
        raise


@routes.post("/api/files")
async def upload(request: web.Request) -> web.Response:
    name = _clean(request.query.get("name", ""))
    ending = ENDING.search(name)
    saved_as = f"app-{secrets.token_hex(16)}{ending[0].lower() if ending else ''}"
    folder = request.app[CONTEXT].uploads
    await receive(request, folder / saved_as, MAX_FILE, TOO_BIG)
    return web.json_response({"id": saved_as, "name": name})


def _attached(context: Context, one: Any) -> tuple[str, str]:
    """(line for the task, name); only files that came in through the app count."""
    known = one if isinstance(one, dict) else {}
    saved_as, name = known.get("id"), known.get("name")
    if not isinstance(saved_as, str) or not isinstance(name, str):
        raise AppError(INVALID)
    target = context.uploads / saved_as
    if not SAVED.fullmatch(saved_as) or not target.is_file():
        raise AppError(INVALID)
    name = _clean(name)
    return t("file.attached", path=target, name=name), name


def attached(context: Context, files: Any) -> tuple[list[str], list[str]]:
    """(lines for the task, names for the chat) of the files sent with a message."""
    if not isinstance(files, list) or len(files) > MAX_FILES:
        raise AppError(INVALID)
    found = [_attached(context, one) for one in files]
    return [line for line, _ in found], [name for _, name in found]
