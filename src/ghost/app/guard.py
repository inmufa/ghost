"""Checks around every request: who asks, from which page, and what goes out with it."""

import base64
import hashlib
import logging
import re
import secrets
from collections.abc import Awaitable, Callable

from aiohttp import web

from ghost.app.access import cookies, devices, init_data
from ghost.app.context import CONTEXT
from ghost.app.errors import (
    BROKEN,
    FORBIDDEN,
    INVALID,
    NOT_FOUND,
    SIGNED_OUT,
    TOO_BIG,
    AppError,
    answer,
)

log = logging.getLogger(__name__)
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]
DEVICE = web.RequestKey("device", devices.Device)
TELEGRAM = "X-Telegram-Init-Data"
OPEN_DOORS = frozenset({"/api/door/keys", "/api/door/first", "/api/door/enter"})
READS = frozenset({"GET", "HEAD"})
INLINE = re.compile(r"<(script|style)(?:\s[^>]*)?>(.*?)</\1>", re.DOTALL)
BY_STATUS = {404: NOT_FOUND, 405: NOT_FOUND, 413: TOO_BIG, 403: FORBIDDEN}
FIXED = {
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
    "Cross-Origin-Resource-Policy": "same-origin",
}
API_POLICY = "default-src 'none'; frame-ancestors 'none'"


def page_policy(page: str) -> str:
    """Only our own files, Telegram's script and the exact inline blocks of the page."""
    hashes: dict[str, list[str]] = {"script": [], "style": []}
    for kind, text in INLINE.findall(page):
        if text.strip():
            digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
            hashes[kind].append(f"'sha256-{digest}'")
    scripts = " ".join(["'self'", "https://telegram.org", *hashes["script"]])
    styles = " ".join(["'self'", *hashes["style"]])
    return "; ".join(
        (
            "default-src 'none'",
            f"script-src {scripts}",
            f"style-src {styles}",
            "style-src-attr 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "font-src 'self'",
            "media-src 'self' blob:",
            "connect-src 'self'",
            "manifest-src 'self'",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors https://web.telegram.org",
        )
    )


async def add_headers(_request: web.Request, response: web.StreamResponse) -> None:
    response.headers.update(FIXED)
    response.headers.setdefault("Content-Security-Policy", API_POLICY)
    response.headers.setdefault("Cache-Control", "no-store")


@web.middleware
async def explain(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Every failure leaves as the same short JSON, never with its inner text."""
    try:
        return await handler(request)
    except AppError as error:
        return answer(error)
    except web.HTTPException as error:
        return answer(AppError(BY_STATUS.get(error.status, INVALID)))
    except Exception:
        number = secrets.token_hex(4)
        log.exception("request %s to %r failed", number, request.path)
        response = answer(AppError(BROKEN))
        response.headers["X-Request-ID"] = number
        return response


@web.middleware
async def check(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Changes come only from our own page; all but the door needs a signed-in device."""
    context = request.app[CONTEXT]
    if (
        request.method not in READS
        and request.headers.get("Origin", "") != context.origin
    ):
        raise AppError(FORBIDDEN)
    if request.path.startswith("/api/") and request.path not in OPEN_DOORS:
        token = request.cookies.get(cookies.SESSION, "")
        device = devices.find(context.paths, token) if token else None
        if device is None:
            raise AppError(SIGNED_OUT)
        # Telegram accounts on one phone share cookies; only the owner's may use them.
        if opened_by := request.headers.get(TELEGRAM, ""):
            settings = context.settings
            init_data.check(
                opened_by, context.bot.token, settings.ALLOWED_IDS, signing_in=False
            )
        request[DEVICE] = device
    return await handler(request)
