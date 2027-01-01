"""The button beside the message field in the owner's chat with the bot."""

import asyncio

from aiogram import Bot
from aiogram.types import MenuButtonDefault, MenuButtonWebApp, WebAppInfo

from ghost.settings import BotSettings

LABEL = "Ghost"


async def _set(settings: BotSettings, *, is_app: bool) -> None:
    button = (
        MenuButtonWebApp(text=LABEL, web_app=WebAppInfo(url=settings.APP_URL))
        if is_app
        else MenuButtonDefault()
    )
    async with Bot(settings.BOT_TOKEN.get_secret_value()) as bot:
        await bot.set_chat_menu_button(
            chat_id=settings.REPORT_CHAT_ID, menu_button=button
        )


def switch(settings: BotSettings, *, is_app: bool) -> str:
    if is_app and not settings.APP_URL:
        msg = "set APP_URL in bot.env first"
        raise ValueError(msg)
    asyncio.run(_set(settings, is_app=is_app))
    return "the menu button opens the app" if is_app else "the menu button is as before"
