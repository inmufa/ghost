import asyncio
import logging
import os
import subprocess
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from ghost.app.context import Context
from ghost.app.server import serve
from ghost.bot import progress, topics
from ghost.bot.delivery_loop import delivery_loop
from ghost.bot.handlers import build_router
from ghost.bot.middlewares.allowlist import AllowlistMiddleware
from ghost.bot.middlewares.app_only import AppOnlyMiddleware
from ghost.bot.middlewares.markdown import BoldMiddleware
from ghost.bot.mirroring import mirror_loop
from ghost.bot.supervise import supervise
from ghost.bot.waitloop import wait_loop
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.settings import BotSettings

COMMAND_NAMES = (
    "status",
    "sessions",
    "queue",
    "send",
    "stop",
    "close",
    "new",
    "compact",
    "model",
    "account",
    "usage",
    "waits",
    "tasks",
    "retry",
    "pending",
    "chats",
    "remind",
    "intent",
    "venice",
    "login",
    "doctor",
    "help",
)
COMMANDS = [
    BotCommand(command=name, description=t(f"command.{name}")) for name in COMMAND_NAMES
]

DEFAULTS = DefaultBotProperties(
    parse_mode=ParseMode.HTML, link_preview_is_disabled=True
)


def keep_awake() -> None:
    """A Mac does not fall asleep by itself while the bot runs, on battery too."""
    if sys.platform == "darwin":
        subprocess.Popen(  # noqa: S603
            ["caffeinate", "-i", "-w", str(os.getpid())],  # noqa: S607
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


async def run() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = BotSettings()
    paths = StatePaths(settings.STATE_DIR)
    paths.ensure()
    keep_awake()
    registry = ProjectRegistry(settings.projects_file)
    bot = Bot(
        settings.BOT_TOKEN.get_secret_value(),
        default=DEFAULTS,
    )
    bot.session.middleware(BoldMiddleware())
    dispatcher = Dispatcher(settings=settings, paths=paths, registry=registry)
    dispatcher.update.outer_middleware(AllowlistMiddleware(settings.ALLOWED_IDS))
    if not settings.has_chat:
        dispatcher.message.outer_middleware(AppOnlyMiddleware(settings))
    dispatcher.include_router(build_router())
    await bot.set_my_commands(COMMANDS)
    await topics.setup(bot, paths, wanted=settings.has_chat)
    if settings.has_chat:
        progress.resume(bot, paths)
    loops = {
        "delivery": lambda: delivery_loop(bot, settings, paths),
        "waits": lambda: wait_loop(bot, settings, paths),
        "windows": lambda: mirror_loop(bot, settings, paths),
    }
    if settings.APP_URL:
        context = Context(bot, settings, paths, registry)
        loops["app"] = lambda: serve(context)
    running = [
        asyncio.create_task(supervise(name, loop, bot, settings))
        for name, loop in loops.items()
    ]
    try:
        await dispatcher.start_polling(
            bot, allowed_updates=dispatcher.resolve_used_update_types()
        )
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
        await bot.session.close()
