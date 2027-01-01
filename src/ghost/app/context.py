"""What every handler of the app works with."""

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from aiogram import Bot
from aiohttp import web

from ghost.app.access.lockout import Lockout
from ghost.app.errors import INVALID, AppError
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.settings import Settings


@dataclass
class Context:
    bot: Bot
    settings: Settings
    paths: StatePaths
    registry: ProjectRegistry
    lockout: Lockout = field(default_factory=Lockout)
    password_turn: asyncio.Lock = field(default_factory=asyncio.Lock)
    voice_turn: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def origin(self) -> str:
        parts = urlsplit(self.settings.APP_URL)
        return f"{parts.scheme}://{parts.netloc}"

    @property
    def uploads(self) -> Path:
        return self.paths.attachments


CONTEXT = web.AppKey("context", Context)


async def body_of(request: web.Request) -> dict[str, Any]:
    """The JSON object of a request; anything else is refused."""
    if request.content_type != "application/json":
        raise AppError(INVALID)
    try:
        body = json.loads(await request.read())
    except (ValueError, RecursionError) as error:
        raise AppError(INVALID) from error
    if not isinstance(body, dict):
        raise AppError(INVALID)
    return body


def text_of(body: dict[str, Any], name: str, limit: int, *, needed: bool = True) -> str:
    value = body.get(name, "")
    if not isinstance(value, str) or len(value) > limit:
        raise AppError(INVALID)
    if needed and not value.strip():
        raise AppError(INVALID)
    try:
        value.encode()
    except UnicodeEncodeError as error:
        raise AppError(INVALID) from error
    return value
