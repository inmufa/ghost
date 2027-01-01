"""Signing in: login and password, then Telegram's own proof or the owner's yes."""

import asyncio
import logging
from pathlib import Path

from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton
from aiohttp import web

from ghost.app.access import cookies, devices, init_data, names, password
from ghost.app.access.lockout import network_of
from ghost.app.context import CONTEXT, Context, body_of, text_of
from ghost.app.errors import (
    INVALID,
    LOCKED,
    OLD_TELEGRAM,
    PASSWORD_SET,
    WRONG_KEYS,
    AppError,
)
from ghost.bot.alerts.buttons import open_button
from ghost.bot.callbacks import KnockCb
from ghost.bot.formatting import esc
from ghost.bot.keyboards import side_by_side
from ghost.locales import t

log = logging.getLogger(__name__)
routes = web.RouteTableDef()


def address_of(request: web.Request) -> str:
    """Only nginx can reach this port, and it always sets the real address itself."""
    return request.headers.get("X-Real-IP") or request.remote or ""


async def tell(context: Context, text: str, *buttons: InlineKeyboardButton) -> None:
    try:
        await context.bot.send_message(
            context.settings.REPORT_CHAT_ID, text, reply_markup=side_by_side(buttons)
        )
    except (TelegramAPIError, OSError) as error:
        log.warning("the owner was not told: %s", type(error).__name__)


async def _check_telegram(context: Context, address: str, proof: str) -> None:
    try:
        init_data.check(
            proof,
            context.bot.token,
            context.settings.ALLOWED_IDS,
            signing_in=True,
        )
    except AppError as error:
        if error.code != OLD_TELEGRAM:
            context.lockout.count(address)
        raise


async def _check_password(
    context: Context, address: str, login: str, secret: str, *, is_telegram: bool
) -> None:
    """One check at a time: each takes memory, and tries must not run side by side."""
    async with context.password_turn:
        if wait := context.lockout.wait(address, is_owner_telegram=is_telegram):
            raise AppError(LOCKED, retry_after=wait)
        context.lockout.count(address)
        is_right = await asyncio.to_thread(
            password.is_right, context.settings.APP_FILE, login, secret
        )
        if is_right:
            context.lockout.forgive(address)
            return
        is_locked = context.lockout.wait(address, is_owner_telegram=is_telegram)
    if is_locked:
        text = t("app.locked", address=esc(network_of(address)))
        await tell(context, text, open_button(context.settings))
    raise AppError(WRONG_KEYS)


async def _announce(context: Context, knock: devices.Knock) -> None:
    """The first device is allowed in Telegram, later ones on a signed-in device."""
    if devices.signed_in(context.paths):
        text = t("app.knock.next", name=esc(knock.name), code=knock.code)
        await tell(context, text, open_button(context.settings))
        return
    text = t("app.knock.first", name=esc(knock.name), code=knock.code)
    await tell(
        context,
        text,
        *(
            InlineKeyboardButton(
                text=t(f"app.knock.{action}"),
                callback_data=KnockCb(action=action, key=knock.id).pack(),
            )
            for action in ("allow", "refuse")
        ),
    )


def _let_in(context: Context, request: web.Request, *, is_framed: bool) -> web.Response:
    """Signs in the Telegram app this request came from."""
    name = names.of(request.headers.get("User-Agent", ""), is_telegram=True)
    response = web.json_response({"state": "allowed"})
    token = devices.sign_in(context.paths, name)
    cookies.give_session(response, token, is_framed=is_framed)
    return response


@routes.post("/api/door/keys")
async def keys(request: web.Request) -> web.Response:
    context, body = request.app[CONTEXT], await body_of(request)
    login = text_of(body, "login", password.MAX_LOGIN)
    secret = text_of(body, "password", password.MAX_LENGTH)
    proof = text_of(body, "init_data", init_data.MAX_CHARS, needed=False)
    address, is_telegram = address_of(request), bool(proof)
    if wait := context.lockout.wait(address, is_owner_telegram=is_telegram):
        raise AppError(LOCKED, retry_after=wait)
    if is_telegram:
        await _check_telegram(context, address, proof)
    await _check_password(context, address, login, secret, is_telegram=is_telegram)
    if is_telegram:
        return _let_in(context, request, is_framed=body.get("is_framed") is True)
    name = names.of(request.headers.get("User-Agent", ""), is_telegram=False)
    knock, token = devices.knock(context.paths, name)
    await _announce(context, knock)
    response = web.json_response({"state": "waiting", "code": knock.code})
    cookies.give_knock(response, token)
    return response


def _for_a_browser(context: Context, file: Path) -> dict:
    """Outside Telegram: only whether to send the owner there, and to which bot."""
    if password.is_set(file):
        return {"is_free": False}
    name = context.paths.bot_name
    return {"is_free": True, "bot": name.read_text().strip() if name.exists() else ""}


@routes.post("/api/door/first")
async def first(request: web.Request) -> web.Response:
    """The owner chooses the password, in their Telegram and only while none is set."""
    context, body = request.app[CONTEXT], await body_of(request)
    proof = text_of(body, "init_data", init_data.MAX_CHARS, needed=False)
    address, file = address_of(request), context.settings.APP_FILE
    if not proof and "password" not in body:
        return web.json_response(_for_a_browser(context, file))
    if wait := context.lockout.wait(address, is_owner_telegram=bool(proof)):
        raise AppError(LOCKED, retry_after=wait)
    await _check_telegram(context, address, proof)
    if "password" not in body:
        return web.json_response({"is_free": not password.is_set(file)})
    login = text_of(body, "login", password.MAX_LOGIN).strip()
    secret = text_of(body, "password", password.MAX_LENGTH)
    if password.problem(login, secret):
        raise AppError(INVALID)
    async with context.password_turn:
        if password.is_set(file):
            raise AppError(PASSWORD_SET)
        await asyncio.to_thread(password.save_first, file, login, secret)
    devices.sign_out(context.paths)
    response = _let_in(context, request, is_framed=body.get("is_framed") is True)
    name = names.of(request.headers.get("User-Agent", ""), is_telegram=True)
    await tell(context, t("app.first", name=esc(name)), open_button(context.settings))
    return response


@routes.post("/api/door/enter")
async def enter(request: web.Request) -> web.Response:
    """Asked again and again by a waiting browser until the owner answers."""
    token = request.cookies.get(cookies.KNOCK, "")
    state, session = devices.enter(request.app[CONTEXT].paths, token)
    response = web.json_response({"state": state})
    if state != "waiting":
        cookies.drop(response, cookies.KNOCK)
    if session:
        cookies.give_session(response, session, is_framed=False)
    return response
