"""The owner's login and password: a scrypt hash in one private file."""

import base64
import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

from ghost.app.errors import NO_PASSWORD, PASSWORD_SET, AppError

MIN_LENGTH = 14
MAX_LENGTH = 256
MAX_LOGIN = 64
SALT_BYTES = 16
COST = {"n": 2**15, "r": 8, "p": 1}
MEMORY = 64 * 1024 * 1024
PRIVATE = 0o600


def _hash(password: str, salt: bytes, cost: dict[str, int]) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, maxmem=MEMORY, **cost)


def problem(login: str, password: str) -> str:
    """Why this pair cannot be saved, or empty."""
    if not login or len(login) > MAX_LOGIN:
        return f"the login needs 1 to {MAX_LOGIN} characters"
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        return f"the password needs {MIN_LENGTH} to {MAX_LENGTH} characters"
    return ""


def is_set(file: Path) -> bool:
    """A file that cannot be read still counts: only a missing one is free to choose."""
    return os.path.lexists(file)


def _stage(file: Path, login: str, password: str) -> Path:
    salt = secrets.token_bytes(SALT_BYTES)
    body = {
        "login": login,
        "salt": base64.b64encode(salt).decode(),
        "hash": base64.b64encode(_hash(password, salt, COST)).decode(),
        "cost": COST,
    }
    file.parent.mkdir(parents=True, exist_ok=True)
    staging = file.with_name(f".{file.name}.tmp")
    staging.unlink(missing_ok=True)
    staging.touch(mode=PRIVATE)
    staging.write_text(json.dumps(body))
    return staging


def save(file: Path, login: str, password: str) -> None:
    _stage(file, login, password).replace(file)


def save_first(file: Path, login: str, password: str) -> None:
    """Never writes over a password that is there, however it got there."""
    staging = _stage(file, login, password)
    try:
        os.link(staging, file)
    except FileExistsError as error:
        raise AppError(PASSWORD_SET) from error
    finally:
        staging.unlink(missing_ok=True)


def is_right(file: Path, login: str, password: str) -> bool:
    """Takes the same time for a wrong login as for a wrong password."""
    try:
        body = json.loads(file.read_text())
        salt, known = (base64.b64decode(body[name]) for name in ("salt", "hash"))
        saved_login, cost = str(body["login"]), body["cost"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AppError(NO_PASSWORD) from error
    same_password = hmac.compare_digest(_hash(password, salt, cost), known)
    same_login = hmac.compare_digest(login.encode(), saved_login.encode())
    return same_password and same_login
