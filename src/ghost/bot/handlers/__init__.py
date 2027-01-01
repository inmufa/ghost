from aiogram import Router

from ghost.bot.handlers import (
    accounts,
    commands,
    controls,
    door,
    followups,
    ops,
    plans,
    schedule,
    signin,
    unknown,
    venice,
)


def build_router() -> Router:
    root = Router(name="root")
    root.include_routers(
        commands.router,
        controls.router,
        accounts.router,
        ops.router,
        plans.router,
        followups.router,
        schedule.router,
        venice.router,
        signin.router,
        door.router,
        unknown.router,
    )
    return root
