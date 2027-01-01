"""Claude Code's own session files: does one exist, is it open, which are recent."""

import json
import re
import subprocess
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

HEAD_BYTES = 200_000
TAIL_BYTES = 1_000_000
TITLE = re.compile(r'"(customTitle|aiTitle)":"((?:[^"\\]|\\.)*)"')
CWD = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
LIST_TIMEOUT = 20
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
CONTINUED = "This session is being continued"
NOT_TYPED = ("isMeta", "isSidechain", "isCompactSummary")


@dataclass(frozen=True)
class Transcript:
    session: str
    title: str
    cwd: str
    used: float


@dataclass(frozen=True)
class Words:
    """The last thing asked in a session and the last thing it said."""

    asked: str = ""
    asked_at: float = 0.0
    answered: str = ""
    answered_at: float = 0.0


def find(config_dir: Path, session: str) -> Path | None:
    folder = config_dir.expanduser() / "projects"
    return next(folder.glob(f"*/{session}.jsonl"), None) if session else None


def read(file: Path) -> Transcript:
    size = file.stat().st_size
    with file.open("rb") as source:
        head = source.read(HEAD_BYTES).decode(errors="ignore")
        source.seek(max(0, size - TAIL_BYTES))
        tail = source.read().decode(errors="ignore")
    titles = dict(TITLE.findall(head + "\n" + tail))
    cwd = CWD.search(head)
    title = titles.get("customTitle") or titles.get("aiTitle") or ""
    return Transcript(
        session=file.stem,
        title=json.loads(f'"{title}"'),
        cwd=json.loads(f'"{cwd[1]}"') if cwd else "",
        used=file.stat().st_mtime,
    )


def _said(event: dict) -> str:
    content = (event.get("message") or {}).get("content", "")
    if isinstance(content, str):
        return content.strip()
    blocks = [block for block in content if isinstance(block, dict)]
    return "\n".join(
        block["text"] for block in blocks if block.get("type") == "text"
    ).strip()


def _typed(event: dict) -> str:
    """What a person wrote, without what the program adds around it."""
    text = REMINDER.sub("", _said(event)).strip()
    return "" if text.startswith(("<", CONTINUED)) else text


def _at(event: dict) -> float:
    try:
        return datetime.fromisoformat(str(event.get("timestamp", ""))).timestamp()
    except ValueError:
        return 0.0


def _events_backwards(file: Path) -> Iterator[dict]:
    with file.open("rb") as source:
        source.seek(max(0, file.stat().st_size - TAIL_BYTES))
        lines = source.read().splitlines()
    for line in reversed(lines):
        if b'"user"' not in line and b'"assistant"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and not any(event.get(key) for key in NOT_TYPED):
            yield event


def words(file: Path) -> Words:
    answered = answered_at = None
    for event in _events_backwards(file):
        if event.get("type") == "assistant" and answered is None:
            if text := _said(event):
                answered, answered_at = text, _at(event)
        elif event.get("type") == "user" and (text := _typed(event)):
            return Words(text, _at(event), answered or "", answered_at or 0.0)
    return Words(answered=answered or "", answered_at=answered_at or 0.0)


class Tail:
    """New main-conversation events of a session file, read as they are written."""

    def __init__(self, file: Path, offset: int | None = None) -> None:
        self.file = file
        self.offset = file.stat().st_size if offset is None else offset

    def events(self) -> list[dict]:
        try:
            with self.file.open("rb") as source:
                source.seek(self.offset)
                new = source.read()
        except OSError:
            return []
        whole = new[: new.rfind(b"\n") + 1]
        self.offset += len(whole)
        found = []
        for line in whole.splitlines():
            if b'"assistant"' not in line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and not event.get("isSidechain"):
                found.append(event)
        return found


def recent(config_dir: Path, count: int, skip: set[str]) -> list[Transcript]:
    files = (config_dir.expanduser() / "projects").glob("*/*.jsonl")
    newest = sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)
    found = []
    for file in newest:
        if file.stem in skip:
            continue
        item = read(file)
        if item.title and item.cwd and Path(item.cwd).is_dir():
            found.append(item)
        if len(found) == count:
            break
    return found


def open_windows(claude: str, env: dict[str, str]) -> list[dict]:
    """Every live Claude Code window of the account, with its state."""
    try:
        done = subprocess.run(  # noqa: S603
            [claude, "agents", "--json"],
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=LIST_TIMEOUT,
        )
        live = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    return [row for row in live if row.get("pid")]


def open_window(claude: str, env: dict[str, str], session: str) -> dict | None:
    """The live Claude Code window or background session that holds this session."""
    found = open_windows(claude, env)
    return next((row for row in found if row.get("sessionId") == session), None)


def ago(moment: float) -> str:
    minutes = int((time.time() - moment) / 60)
    if minutes < 60:  # noqa: PLR2004
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago" if hours < 48 else f"{hours // 24}d ago"  # noqa: PLR2004
