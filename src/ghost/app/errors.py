"""Every refusal the app can answer with: a stable number, a status and a text."""

from aiohttp import web

from ghost.locales import t

BROKEN = 1000
INVALID = 1001
NOT_FOUND = 1002
FORBIDDEN = 1003
TOO_BIG = 1004

SIGNED_OUT = 2000
WRONG_KEYS = 2001
LOCKED = 2002
NOT_YOUR_TELEGRAM = 2003
OLD_TELEGRAM = 2004
NO_PASSWORD = 2005
PASSWORD_SET = 2006

GONE = 3000
CANNOT_CLOSE = 3001
NOT_HEARD = 3002
NO_MEMORY = 3003
TOO_LONG = 3004
NO_SPEECH = 3005

STATUS = {
    BROKEN: 500,
    INVALID: 400,
    NOT_FOUND: 404,
    FORBIDDEN: 403,
    TOO_BIG: 413,
    SIGNED_OUT: 401,
    WRONG_KEYS: 401,
    LOCKED: 429,
    NOT_YOUR_TELEGRAM: 403,
    OLD_TELEGRAM: 401,
    NO_PASSWORD: 503,
    PASSWORD_SET: 409,
    GONE: 409,
    CANNOT_CLOSE: 409,
    NOT_HEARD: 422,
    NO_MEMORY: 503,
    TOO_LONG: 413,
    NO_SPEECH: 503,
}


class AppError(Exception):
    def __init__(self, code: int, *, retry_after: int = 0) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def answer(error: AppError) -> web.Response:
    entry = {
        "key": None,
        "code": error.code,
        "show": error.code != BROKEN,
        "icon_type": "error",
        "type": "domain_error",
        "messages": [t(f"app.error.{error.code}")],
    }
    headers = {"Retry-After": str(error.retry_after)} if error.retry_after else {}
    return web.json_response([entry], status=STATUS[error.code], headers=headers)
