from aiogram import Router
from aiogram.types import Message

from ghost.locales import t

router = Router(name="unknown")


@router.message()
async def unknown(message: Message) -> None:
    await message.answer(t("unknown"))
