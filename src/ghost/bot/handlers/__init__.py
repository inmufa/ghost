from aiogram import Router

from ghost.bot.handlers import (
    approvals,
    commands,
    controls,
    files,
    ops,
    plans,
    questions,
    schedule,
    tasks,
    text,
    unknown,
    voice,
)


def build_router() -> Router:
    root = Router(name="root")
    root.include_routers(
        commands.router,
        controls.router,
        ops.router,
        approvals.router,
        plans.router,
        questions.router,
        schedule.router,
        tasks.router,
        voice.router,
        files.router,
        text.router,
        unknown.router,
    )
    return root
