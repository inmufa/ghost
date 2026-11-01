from aiogram import Bot
from aiogram.client.session.middlewares.base import (
    BaseRequestMiddleware,
    NextRequestMiddlewareType,
)
from aiogram.methods import TelegramMethod
from aiogram.methods.base import TelegramType

from ghost.bot.formatting import BOLD

FIELDS = ("text", "caption")


class BoldMiddleware(BaseRequestMiddleware):
    """Turn leftover markdown **bold** in outgoing HTML text into <b> tags."""

    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> TelegramType:
        for field in FIELDS:
            value = getattr(method, field, None)
            if isinstance(value, str) and "**" in value:
                setattr(method, field, BOLD.sub(r"<b>\1</b>", value))
        return await make_request(bot, method)
