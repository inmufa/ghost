"""Transcripts of voice notes: shown at once, then on top of the answer to them."""

import contextlib
import json
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from ghost import outbox
from ghost.bot.formatting import esc
from ghost.bot.layout import Part
from ghost.locales import t
from ghost.paths import StatePaths


@dataclass(frozen=True)
class Heard:
    chat_id: int
    message_id: int
    text: str


def keep(paths: StatePaths, key: str, entries: list[dict]) -> None:
    """Remember the transcripts among the messages that a run answers."""
    found = [entry["heard"] for entry in entries if entry.get("heard")]
    if found:
        with (paths.activity / f"{key}.heard").open("a") as file:
            file.writelines(json.dumps(item) + "\n" for item in found)


def of(paths: StatePaths, key: str) -> list[Heard]:
    try:
        lines = (paths.activity / f"{key}.heard").read_text().splitlines()
    except OSError:
        return []
    return [Heard(**json.loads(line)) for line in lines]


def quoted(part: Part, notes: list[Heard]) -> Part | None:
    """The answer with the transcripts on top; None when that is too long."""
    text = "\n".join(note.text for note in notes)
    if not notes or len(text) + len(part.plain) > outbox.CHUNK:
        return None
    head = t("voice.heard", heard=esc(text), tag="")
    return Part(f"{head}\n{part.html}", f"{text}\n\n{part.plain}")


async def clear(bot: Bot, paths: StatePaths, key: str, notes: list[Heard]) -> None:
    (paths.activity / f"{key}.heard").unlink(missing_ok=True)
    for note in notes:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(note.chat_id, note.message_id)
