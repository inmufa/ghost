"""Which chat this program works for, and where its current step is shown."""

import os
import sys
from collections.abc import Mapping
from pathlib import Path

from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sharing import processes
from ghost.sharing.line import Chat

# The worker sets these two; Claude Code sets the others for all it starts.
TITLE, STEP = "GHOST_TASK_TITLE", "GHOST_STEP_FILE"
CLAUDE, SESSION = "CLAUDE_PID", "CLAUDE_CODE_SESSION_ID"


def current(paths: StatePaths, env: Mapping[str, str]) -> Chat:
    """The Claude process that started us, or this program when none did."""
    number = env.get(CLAUDE, "")
    claude = processes.of(int(number)) if number.isdecimal() else None
    if claude is None or not claude.is_alive:
        return Chat(t("share.terminal"), processes.of(os.getpid()))
    return Chat(env.get(TITLE) or _window(paths, env), claude)


def _window(paths: StatePaths, env: Mapping[str, str]) -> str:
    from ghost import saved  # noqa: PLC0415 - only windows need this slow import

    slug = _task(paths, env)
    if slug == saved.GENERAL:
        return saved.router().title
    found = saved.get(paths, slug) if slug else None
    return found.title if found else t("share.window")


def _task(paths: StatePaths, env: Mapping[str, str]) -> str:
    from ghost import chat, saved  # noqa: PLC0415 - only windows need this slow import

    session = env.get(SESSION)
    for slug in (*saved.load(paths), saved.GENERAL):
        if session in (chat.entry(paths, slug).get("sessions") or {}).values():
            return slug
    return ""


def step_file(paths: StatePaths, env: Mapping[str, str]) -> Path | None:
    """The step of the run that waits; a window has one only while it works for us."""
    if given := env.get(STEP):
        return Path(given)
    from ghost import slots  # noqa: PLC0415 - only windows need this slow import

    active = slots.running(paths).get(_task(paths, env) or "-")
    return paths.activity / active["key"] if active else None


class Step:
    """Says the wait to who started us and as the chat's step, until it is over."""

    def __init__(self, file: Path | None) -> None:
        self._file = file
        self._said = self._shown = self._earlier = ""

    def show(self, text: str) -> None:
        if text != self._said:
            sys.stderr.write(f"{text}\n")
            sys.stderr.flush()
            self._said = text
        if self._file is None:
            return
        now = self._file.read_text() if self._file.exists() else ""
        if now == text:
            return
        if now != self._shown:
            self._earlier = now
        self._file.write_text(text)
        self._shown = text

    def restore(self) -> None:
        if self._file and self._shown and self._file.read_text() == self._shown:
            self._file.write_text(self._earlier)
