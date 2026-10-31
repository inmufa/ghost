from aiogram import Router

from ghost.bot.handlers import approvals, commands, controls, text, unknown, voice


def build_router() -> Router:
    root = Router(name="root")
    root.include_routers(
        commands.router,
        controls.router,
        approvals.router,
        voice.router,
        text.router,
        unknown.router,
    )
    return root
