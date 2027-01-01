"""Ending the sign-in of one device or of all."""

from aiohttp import web

from ghost.app.access import cookies, devices
from ghost.app.context import CONTEXT, body_of, text_of
from ghost.app.errors import NOT_FOUND, AppError
from ghost.app.guard import DEVICE
from ghost.app.view.live import HUB

routes = web.RouteTableDef()
MAX_ID = 64


async def _done(request: web.Request, *, is_this_one: bool) -> web.Response:
    await request.app[HUB].look()
    response = web.Response(status=204)
    if is_this_one:
        cookies.drop(response, cookies.SESSION)
    return response


@routes.post("/api/devices/sign-out")
async def one(request: web.Request) -> web.Response:
    device_id = text_of(await body_of(request), "id", MAX_ID)
    if not devices.sign_out(request.app[CONTEXT].paths, device_id):
        raise AppError(NOT_FOUND)
    return await _done(request, is_this_one=device_id == request[DEVICE].id)


@routes.post("/api/devices/sign-out-all")
async def everyone(request: web.Request) -> web.Response:
    devices.sign_out(request.app[CONTEXT].paths)
    return await _done(request, is_this_one=True)
