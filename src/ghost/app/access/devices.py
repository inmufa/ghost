"""Signed-in devices, and the ones that knock and wait for the owner's yes.

Only hashes of the cookies are stored. A knock is a browser that knew the login and
password; it gets in after the owner allows it on a signed-in device or in Telegram.
"""

import hashlib
import json
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from ghost import filelock, files
from ghost.paths import StatePaths

SESSION_SECONDS = 30 * 24 * 60 * 60
KNOCK_SECONDS = 10 * 60
SEEN_EVERY = 60
MAX_KNOCKS = 3
TOKEN_BYTES = 32
PRIVATE = 0o600

Answer = Literal["waiting", "allowed", "refused"]


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    hash: str
    at: float
    seen: float


@dataclass(frozen=True)
class Knock:
    id: str
    name: str
    hash: str
    at: float
    code: str
    answer: Answer = "waiting"


@dataclass
class _Book:
    devices: list[Device]
    knocks: list[Knock]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _file(paths: StatePaths) -> Path:
    folder = paths.root / "app"
    folder.mkdir(exist_ok=True)
    return folder / "devices.json"


def _read(file: Path) -> _Book:
    """Anything unreadable counts as nobody signed in."""
    now = time.time()
    try:
        body = json.loads(file.read_text())
        devices = [Device(**row) for row in body["devices"]]
        knocks = [Knock(**row) for row in body["knocks"]]
    except (OSError, ValueError, KeyError, TypeError):
        return _Book([], [])
    return _Book(
        [one for one in devices if now - one.at < SESSION_SECONDS],
        [one for one in knocks if now - one.at < KNOCK_SECONDS],
    )


@contextmanager
def _changing(paths: StatePaths) -> Iterator[_Book]:
    file = _file(paths)
    with filelock.held(file):
        book = _read(file)
        yield book
        file.touch(mode=PRIVATE)
        files.write_json(file, asdict(book))
        file.chmod(PRIVATE)


def signed_in(paths: StatePaths) -> list[Device]:
    return _read(_file(paths)).devices


def waiting(paths: StatePaths) -> list[Knock]:
    knocks = _read(_file(paths)).knocks
    return [one for one in knocks if one.answer == "waiting"]


def find(paths: StatePaths, token: str) -> Device | None:
    """The live device this cookie belongs to."""
    wanted = _hash(token)
    devices = signed_in(paths)
    found = next((one for one in devices if one.hash == wanted), None)
    if found and time.time() - found.seen > SEEN_EVERY:
        _touch(paths, found.id)
    return found


def _touch(paths: StatePaths, device_id: str) -> None:
    with _changing(paths) as book:
        book.devices = [
            Device(**{**asdict(one), "seen": time.time()})
            if one.id == device_id
            else one
            for one in book.devices
        ]


def _new_device(name: str) -> tuple[Device, str]:
    token, now = secrets.token_urlsafe(TOKEN_BYTES), time.time()
    return Device(secrets.token_hex(8), name, _hash(token), now, now), token


def sign_in(paths: StatePaths, name: str) -> str:
    device, token = _new_device(name)
    with _changing(paths) as book:
        book.devices.append(device)
    return token


def knock(paths: StatePaths, name: str) -> tuple[Knock, str]:
    token = secrets.token_urlsafe(TOKEN_BYTES)
    code = f"{secrets.randbelow(100):02d}"
    fresh = Knock(secrets.token_hex(8), name, _hash(token), time.time(), code)
    with _changing(paths) as book:
        book.knocks = [*book.knocks, fresh][-MAX_KNOCKS:]
    return fresh, token


def settle(paths: StatePaths, knock_id: str, *, is_allowed: bool) -> bool:
    """False when the knock is over or was answered before."""
    answer: Answer = "allowed" if is_allowed else "refused"
    with _changing(paths) as book:
        for index, one in enumerate(book.knocks):
            if one.id == knock_id and one.answer == "waiting":
                book.knocks[index] = Knock(**{**asdict(one), "answer": answer})
                return True
    return False


def _knock_of(book: _Book, token: str) -> Knock | None:
    wanted = _hash(token)
    return next((one for one in book.knocks if one.hash == wanted), None)


def enter(paths: StatePaths, token: str) -> tuple[Answer, str]:
    """(answer, session token): an allowed knock becomes a session exactly once.

    Anybody may ask this, so nothing is locked or written before there is an answer.
    """
    asked = _knock_of(_read(_file(paths)), token)
    if asked is None:
        return "refused", ""
    if asked.answer == "waiting":
        return "waiting", ""
    with _changing(paths) as book:
        found = _knock_of(book, token)
        if found is None:
            return "refused", ""
        book.knocks.remove(found)
        if found.answer == "refused":
            return "refused", ""
        device, session = _new_device(found.name)
        book.devices.append(device)
        return "allowed", session


def sign_out(paths: StatePaths, device_id: str = "") -> int:
    """One device, or all of them together with every waiting knock."""
    with _changing(paths) as book:
        before = len(book.devices)
        kept = [one for one in book.devices if device_id and one.id != device_id]
        book.devices = kept
        if not device_id:
            book.knocks = []
        return before - len(kept)
