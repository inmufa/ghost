"""The web server of the app: on this machine only, nginx gives it its address."""

import asyncio

from aiohttp import web

from ghost.app import guard, pages
from ghost.app.access import door
from ghost.app.actions import send, settle, sign_out, tasks, uploads
from ghost.app.context import CONTEXT, Context
from ghost.app.view import live, messages

HOST = "127.0.0.1"
MAX_BODY = 256 * 1024
GOODBYE_SECONDS = 2
ACTIONS = (send, uploads, settle, tasks, sign_out)


def build(context: Context) -> web.Application:
    app = web.Application(
        middlewares=[guard.explain, guard.check], client_max_size=MAX_BODY
    )
    app[CONTEXT] = context
    app.on_response_prepare.append(guard.add_headers)
    live.attach(app)
    for part in (door, messages, live, *ACTIONS, pages):
        app.add_routes(part.routes)
    return app


async def serve(context: Context) -> None:
    runner = web.AppRunner(
        build(context), access_log=None, shutdown_timeout=GOODBYE_SECONDS
    )
    await runner.setup()
    try:
        await web.TCPSite(runner, HOST, context.settings.APP_PORT).start()
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
