"""What the owner and Ghost said in each task, kept for the app to show.

One line per message in talk/<task>.jsonl, only ever added to. A task that is older than
this file starts with the exchanges its chat log still holds.
"""

import json
import time
from pathlib import Path
from typing import Literal

from ghost import chat, filelock, keys
from ghost.paths import StatePaths
from ghost.saved import TEAM_SUFFIX

Side = Literal["me", "ghost"]
TAIL_BYTES = 1_000_000


def _file(paths: StatePaths, slot: str) -> Path:
    folder = paths.root / "talk"
    folder.mkdir(exist_ok=True)
    return folder / f"{slot.removesuffix(TEAM_SUFFIX)}.jsonl"


def _row(side: Side, text: str, files: list[str], at: float) -> dict:
    return {"id": keys.new(), "from": side, "text": text, "files": files, "at": at}


def _seed(paths: StatePaths, slot: str) -> list[dict]:
    known = chat.entry(paths, slot.removesuffix(TEAM_SUFFIX))
    at = known.get("last_at") or time.time()
    rows = []
    for index, past in enumerate(known.get("history") or []):
        for side, name in (("me", "ask"), ("ghost", "answer")):
            if text := past.get(name):
                row = _row(side, text, [], at)
                rows.append({**row, "id": f"0-{index}-{side}"})
    return rows


def _write(file: Path, rows: list[dict]) -> None:
    lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    with file.open("a") as target:
        target.write(lines)


def add(
    paths: StatePaths,
    slot: str,
    side: Side,
    text: str,
    files: list[str] | None = None,
) -> dict:
    row = _row(side, text, files or [], time.time())
    file = _file(paths, slot)
    with filelock.held(file):
        rows = [] if file.exists() else _seed(paths, slot)
        # An answer reaches the chat log just before it reaches this file.
        if rows and text.startswith(rows[-1]["text"]) and side == rows[-1]["from"]:
            rows.pop()
        _write(file, [*rows, row])
    return row


def clear(paths: StatePaths, slot: str) -> None:
    """Start an empty page; the old one stays on the disk."""
    file = _file(paths, slot)
    with filelock.held(file):
        if file.exists():
            file.rename(file.with_suffix(f".{keys.new()}.old"))
        file.touch()


def _tail(file: Path) -> list[str]:
    with file.open("rb") as source:
        size = source.seek(0, 2)
        source.seek(max(0, size - TAIL_BYTES))
        lines = source.read().decode(errors="replace").splitlines()
    return lines[1:] if size > TAIL_BYTES else lines


def last(paths: StatePaths, slot: str, count: int) -> list[dict]:
    """The newest messages, oldest first."""
    file = _file(paths, slot)
    if not file.exists():
        with filelock.held(file):
            if not file.exists():
                _write(file, _seed(paths, slot))
    rows = []
    for line in _tail(file)[-count:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def stamp(paths: StatePaths, slot: str) -> int:
    """Changes when a message is added."""
    try:
        return _file(paths, slot).stat().st_size
    except OSError:
        return -1
