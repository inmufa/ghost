"""Proof from Telegram that the page was opened by the owner's account."""

import hashlib
import hmac
import json
import time
from collections.abc import Collection
from urllib.parse import parse_qsl

from ghost.app.errors import NOT_YOUR_TELEGRAM, OLD_TELEGRAM, AppError

SIGN_IN_AGE = 60 * 60
CLOCK_DRIFT = 60
MAX_CHARS = 8192


def _fields(init_data: str, bot_token: str) -> dict[str, str]:
    """The signed fields, only when Telegram signed them for this bot."""
    if len(init_data) > MAX_CHARS:
        raise AppError(NOT_YOUR_TELEGRAM)
    pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise AppError(NOT_YOUR_TELEGRAM)
    given = fields.pop("hash")
    signed = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, signed.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), given.encode()):
        raise AppError(NOT_YOUR_TELEGRAM)
    return fields


def check(
    init_data: str, bot_token: str, allowed: Collection[int], *, signing_in: bool
) -> None:
    """Refuse unless an allowed account opened the page; sign-in also needs it fresh."""
    try:
        fields = _fields(init_data, bot_token)
        user = json.loads(fields["user"])["id"]
        age = time.time() - int(fields["auth_date"])
    except (KeyError, TypeError, ValueError) as error:
        raise AppError(NOT_YOUR_TELEGRAM) from error
    if type(user) is not int or user not in allowed or age < -CLOCK_DRIFT:
        raise AppError(NOT_YOUR_TELEGRAM)
    if signing_in and age > SIGN_IN_AGE:
        raise AppError(OLD_TELEGRAM)
