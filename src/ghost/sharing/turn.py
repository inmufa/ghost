"""A turn with a shared tool for a program that uses the tool by itself."""

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sharing import chats, line, needs, processes


@contextmanager
def held(paths: StatePaths, tool: str) -> Iterator[None]:
    """Wait for the tool; it stays ours until the block or this program ends."""
    me, step = processes.of(os.getpid()), chats.Step(None)
    use = line.Use(uuid.uuid4().hex, me, ends_itself=True)
    ticket = line.Ticket(chats.current(paths, os.environ), use, me)
    line.take(
        paths.line,
        tool,
        ticket,
        on_wait=lambda ahead: step.show(
            t("share.waiting", tool=needs.label(tool), name=ahead)
        ),
    )
    try:
        yield
    finally:
        line.end(paths.line, use.id, keep=needs.keep)
