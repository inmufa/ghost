from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message

from ghost.bot.alerts.buttons import open_keyboard
from ghost.locales import t
from ghost.settings import Settings

Handler = Callable[[Message, dict[str, Any]], Awaitable[Any]]
WELCOME = ("/start", "/help")


class AppOnlyMiddleware(BaseMiddleware):
    """Talking happens in the app; only the commands it has no screen for stay."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def __call__(
        self, handler: Handler, event: Message, data: dict[str, Any]
    ) -> Any:
        text = event.text or ""
        if text.startswith("/") and not text.startswith(WELCOME):
            return await handler(event, data)
        keyboard = open_keyboard(self._settings)
        return await event.answer(t("app.only"), reply_markup=keyboard)
