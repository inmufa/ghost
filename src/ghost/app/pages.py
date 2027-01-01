"""The built front: one page that is never cached and files that never change."""

import re

from aiohttp import web

from ghost.app.context import CONTEXT
from ghost.app.errors import NOT_FOUND, AppError
from ghost.app.guard import page_policy

routes = web.RouteTableDef()
FOREVER = "public, max-age=31536000, immutable"
ASSET = re.compile(r"[\w-][\w.-]*\.(?:js|css|woff2|svg|png|webp|json)")
ICON = "favicon.svg"


@routes.get("/")
async def page(request: web.Request) -> web.Response:
    file = request.app[CONTEXT].settings.APP_PAGES / "index.html"
    try:
        text = file.read_text()
    except OSError as error:
        raise AppError(NOT_FOUND) from error
    return web.Response(
        text=text,
        content_type="text/html",
        headers={"Content-Security-Policy": page_policy(text)},
    )


def _file(request: web.Request, *parts: str, cache: str) -> web.FileResponse:
    file = request.app[CONTEXT].settings.APP_PAGES.joinpath(*parts)
    if not file.is_file():
        raise AppError(NOT_FOUND)
    return web.FileResponse(file, headers={"Cache-Control": cache})


@routes.get("/favicon.svg")
async def icon(request: web.Request) -> web.FileResponse:
    return _file(request, ICON, cache="public, max-age=86400")


@routes.get("/assets/{name}")
async def asset(request: web.Request) -> web.FileResponse:
    name = request.match_info["name"]
    if not ASSET.fullmatch(name):
        raise AppError(NOT_FOUND)
    return _file(request, "assets", name, cache=FOREVER)
