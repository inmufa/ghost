from aiogram import Router

from ghost.bot.handlers import (
    accounts,
    approvals,
    commands,
    controls,
    door,
    files,
    followups,
    ops,
    plans,
    pushes,
    questions,
    refusals,
    schedule,
    sessions,
    signin,
    suggestions,
    tasks,
    text,
    unknown,
    venice,
    voice,
    waits,
)


def build_router() -> Router:
    root = Router(name="root")
    root.include_routers(
        commands.router,
        controls.router,
        sessions.router,
        accounts.router,
        ops.router,
        approvals.router,
        plans.router,
        pushes.router,
        refusals.router,
        suggestions.router,
        followups.router,
        questions.router,
        schedule.router,
        tasks.router,
        waits.router,
        venice.router,
        signin.router,
        door.router,
        voice.router,
        files.router,
        text.router,
        unknown.router,
    )
    return root
