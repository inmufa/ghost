import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import waits
from ghost.bot.callbacks import WaitCb
from ghost.bot.formatting import esc
from ghost.bot.keyboards import waits_keyboard
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="waits")


def _left(deadline: float) -> str:
    left = max(int(deadline - time.time()), 0)
    return f"{left // 3600}h{left % 3600 // 60:02d}m"


@router.message(Command("waits"))
async def show_waits(message: Message, paths: StatePaths) -> None:
    found = waits.active(paths)
    if not found:
        await message.answer(t("waits.none"))
        return
    lines = [
        t(
            "waits.line",
            index=index,
            say=esc(wait.say),
            project=esc(wait.project),
            every=wait.every,
            left=_left(wait.deadline),
            tries=wait.tries,
        )
        for index, wait in enumerate(found, start=1)
    ]
    await message.answer(
        t("waits.head", lines="\n".join(lines)),
        reply_markup=waits_keyboard([wait.id for wait in found]),
    )


@router.callback_query(WaitCb.filter())
async def cancel_wait(
    query: CallbackQuery, callback_data: WaitCb, paths: StatePaths
) -> None:
    waits.remove(paths, callback_data.id)
    await query.answer(t("wait.cancelled"))
    if isinstance(query.message, Message):
        await show_waits(query.message, paths)
