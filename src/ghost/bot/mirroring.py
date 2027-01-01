"""Writes the work typed into an open window into the task's chat in the app."""

import asyncio

from ghost import mirror, talk
from ghost.paths import StatePaths

TICK_SECONDS = 3


def note(paths: StatePaths, slug: str, session: str) -> None:
    """The request and the answer of the window's turn, each once."""
    turn, shown = mirror.turn_of(paths, session), mirror.shown_of(paths, session)
    is_known = shown is not None and shown.turn == turn.id if turn else True
    if turn is None or (is_known and shown.done):
        return
    if not turn.from_ghost and not is_known:
        talk.add(paths, slug, "me", mirror.redact(turn.text.strip()))
    if turn.done and not turn.from_ghost:
        talk.add(paths, slug, "ghost", turn.answer.strip())
    is_over = turn.done or turn.from_ghost
    mirror.remember(paths, session, mirror.Shown(turn.id, done=is_over))


async def mirror_loop(paths: StatePaths) -> None:
    while True:
        for slug, _account, session in mirror.linked_tasks(paths):
            note(paths, slug, session)
        await asyncio.sleep(TICK_SECONDS)
