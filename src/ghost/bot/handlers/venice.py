import asyncio

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from ghost import venice
from ghost.bot.layout import parts
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

router = Router(name="venice")
FRESH = {"new", "clear"}
# Questions share one conversation, so the next one waits for the answer.
turn = asyncio.Lock()


@router.message(Command("venice"))
async def ask_venice(
    message: Message,
    command: CommandObject,
    bot: Bot,
    settings: Settings,
    paths: StatePaths,
) -> None:
    question = (command.args or "").strip()
    if question.lower() in FRESH:
        async with turn:
            venice.forget(paths)
        await message.answer(t("venice.new"))
        return
    key = venice.key_of(settings.VENICE_KEY_FILE)
    if not key:
        await message.answer(t("venice.no_key"))
        return
    if not question:
        await message.answer(t("venice.usage"))
        return
    typing = ChatActionSender.typing(
        chat_id=message.chat.id, bot=bot, message_thread_id=message.message_thread_id
    )
    try:
        async with turn, typing:
            answer = await venice.ask(paths, key, settings.VENICE_MODEL, question)
    except venice.VeniceError as error:
        await message.answer(t(f"venice.{error.reason}"))
        return
    for part in parts(answer):
        try:
            await message.answer(part.html)
        except TelegramBadRequest:
            await message.answer(part.plain, parse_mode=None)
