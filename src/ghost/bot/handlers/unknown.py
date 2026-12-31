from difflib import get_close_matches

from aiogram import Bot, Router
from aiogram.types import Message

from ghost.bot.formatting import esc
from ghost.locales import t

router = Router(name="unknown")


@router.message()
async def unknown(message: Message, bot: Bot) -> None:
    text = message.text or ""
    if text.startswith("/"):
        given = text.split()[0].split("@")[0]
        known = [f"/{command.command}" for command in await bot.get_my_commands()]
        if close := get_close_matches(given, known, n=1):
            await message.answer(t("unknown.command", given=esc(given), close=close[0]))
            return
    await message.answer(t("unknown"))
