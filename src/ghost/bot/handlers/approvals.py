from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from ghost import pending
from ghost.bot.callbacks import ApprovalCb
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="approvals")


async def _settle(query: CallbackQuery, *, done: bool, label_key: str) -> None:
    await query.answer(t(label_key if done else "approval.handled"))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)


@router.callback_query(ApprovalCb.filter(F.action == "send"))
async def approve(
    query: CallbackQuery, callback_data: ApprovalCb, paths: StatePaths
) -> None:
    done = pending.approve(paths, callback_data.key)
    await _settle(query, done=done, label_key="approval.sending")


@router.callback_query(ApprovalCb.filter(F.action == "cancel"))
async def cancel(
    query: CallbackQuery, callback_data: ApprovalCb, paths: StatePaths
) -> None:
    done = pending.cancel(paths, callback_data.key)
    await _settle(query, done=done, label_key="approval.cancelled")
