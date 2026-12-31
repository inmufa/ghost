"""Work the main chat proposes: it starts when the owner says so."""

from ghost import offers
from ghost.paths import StatePaths

NOTE = "Brief that the main chat proposed for this task, not started yet:"


def put(paths: StatePaths, task: str, payload: dict) -> None:
    offers.put(paths.suggested, task, payload)


def unannounced(paths: StatePaths) -> list[dict]:
    return offers.unannounced(paths.suggested)


def mark_announced(paths: StatePaths, item: dict) -> None:
    offers.mark_announced(paths.suggested, item)


def take(paths: StatePaths, task: str, key: str = "") -> dict | None:
    return offers.take(paths.suggested, task, key)


def absorb(paths: StatePaths, task: str, text: str) -> str:
    """The owner answered in the topic instead: their words come with the brief."""
    payload = take(paths, task)
    return f"{NOTE}\n{payload['text']}\n\nThe owner says:\n{text}" if payload else text
