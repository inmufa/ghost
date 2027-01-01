"""The two cookies of the app: a signed-in device, and a browser that waits."""

from aiohttp import web

from ghost.app.access.devices import KNOCK_SECONDS, SESSION_SECONDS

SESSION = "__Host-ghost"
KNOCK = "__Host-ghost-knock"


def _put(
    response: web.Response, name: str, value: str, seconds: int, *, is_framed: bool
) -> None:
    """A page inside Telegram's website gets a cookie that lives only in that frame."""
    site = "None; Partitioned" if is_framed else "Strict"
    response.headers.add(
        "Set-Cookie",
        f"{name}={value}; Path=/; Max-Age={seconds}; HttpOnly; Secure; SameSite={site}",
    )


def give_session(response: web.Response, token: str, *, is_framed: bool) -> None:
    _put(response, SESSION, token, SESSION_SECONDS, is_framed=is_framed)


def give_knock(response: web.Response, token: str) -> None:
    _put(response, KNOCK, token, KNOCK_SECONDS, is_framed=False)


def drop(response: web.Response, name: str) -> None:
    for is_framed in (False, True):
        _put(response, name, "", 0, is_framed=is_framed)
