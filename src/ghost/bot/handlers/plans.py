from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from ghost import plans, runner
from ghost.bot.callbacks import PlanCb
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="plans")


async def _settle(query: CallbackQuery, label_key: str) -> None:
    await query.answer(t(label_key))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)


@router.callback_query(PlanCb.filter(F.action == "run"))
async def run_plan(
    query: CallbackQuery, callback_data: PlanCb, paths: StatePaths
) -> None:
    plan = plans.take(paths, callback_data.key, approved=True)
    if plan is None:
        await _settle(query, "approval.handled")
        return
    payload = {"kind": "approved_plan", "items": plan.items, "plan": plan.text}
    runner.launch(paths, payload, plan.project)
    await _settle(query, "plan.started")


@router.callback_query(PlanCb.filter(F.action == "skip"))
async def skip_plan(
    query: CallbackQuery, callback_data: PlanCb, paths: StatePaths
) -> None:
    plan = plans.take(paths, callback_data.key, approved=False)
    await _settle(query, "plan.skipped" if plan else "approval.handled")
