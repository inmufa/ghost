from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

from ghost import decisions, plans, slots
from ghost.bot.callbacks import PlanCb
from ghost.bot.progress import show, track
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry

router = Router(name="plans")


async def _settle(query: CallbackQuery, label_key: str) -> None:
    await query.answer(t(label_key))
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)


@router.callback_query(PlanCb.filter(F.action == "run"))
async def run_plan(
    query: CallbackQuery,
    callback_data: PlanCb,
    bot: Bot,
    paths: StatePaths,
    registry: ProjectRegistry,
) -> None:
    done = decisions.start_plan(
        paths, registry.get(), callback_data.key, allow_push=True
    )
    await _settle(query, done.said)
    if done.run and isinstance(query.message, Message):
        slot = slots.name_of(done.project)
        await show(bot, paths, query.message, slot, done.run.stem)


@router.callback_query(PlanCb.filter(F.action == "skip"))
async def skip_plan(
    query: CallbackQuery, callback_data: PlanCb, paths: StatePaths
) -> None:
    plan = plans.take(paths, callback_data.key, approved=False)
    await _settle(query, "plan.skipped" if plan else "approval.handled")


@router.callback_query(PlanCb.filter(F.action == "discuss"))
async def discuss_plan(
    query: CallbackQuery, callback_data: PlanCb, bot: Bot, paths: StatePaths
) -> None:
    done = decisions.discuss_plan(paths, callback_data.key)
    if done.run is None:
        await _settle(query, done.said)
        return
    await query.answer()
    if isinstance(query.message, Message):
        sent = await query.message.reply(t("plan.discussing"))
        track(
            bot,
            sent,
            slots.scoped(paths, slots.name_of(done.project)),
            done.run.stem,
        )
