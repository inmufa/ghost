from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

from ghost import gitinfo, plans, runner, slots
from ghost.bot.callbacks import PlanCb
from ghost.bot.progress import show, track
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.watcher import notice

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
    plan = plans.take(paths, callback_data.key, approved=True)
    if plan is None:
        await _settle(query, "approval.handled")
        return
    project = registry.get().get(plan.project)
    if not plans.is_untouched(plan):
        await _settle(query, "plan.tampered")
        return
    if plan.head and project and gitinfo.head(project.repo) != plan.head:
        await _settle(query, "plan.stale")
        return
    payload = {
        "kind": "approved_plan",
        "items": plan.items,
        "plan": plan.text,
        "allow_push": True,
    }
    run_file = runner.launch(paths, payload, plan.project)
    await _settle(query, "plan.started")
    if isinstance(query.message, Message):
        slot = slots.name_of(plan.project)
        await show(bot, paths, query.message, slot, run_file.stem)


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
    plan = plans.peek(paths, callback_data.key)
    if plan is None:
        await _settle(query, "approval.handled")
        return
    text = t(
        "plan.discuss",
        project=plan.project,
        lines=notice.lines(plan.items),
        plan=plan.text,
    )
    payload = {"source": "bot", "kind": "owner", "text": text}
    run_file = runner.launch(paths, payload, plan.project)
    await query.answer()
    if isinstance(query.message, Message):
        sent = await query.message.reply(t("plan.discussing"))
        track(
            bot,
            sent,
            slots.scoped(paths, slots.name_of(plan.project)),
            run_file.stem,
        )
