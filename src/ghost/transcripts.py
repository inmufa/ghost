"""Claude Code's own session files: does one exist, is it open, which are recent."""

import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

HEAD_BYTES = 200_000
TAIL_BYTES = 1_000_000
TITLE = re.compile(r'"(customTitle|aiTitle)":"((?:[^"\\]|\\.)*)"')
CWD = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
LIST_TIMEOUT = 20


@dataclass(frozen=True)
class Transcript:
    session: str
    title: str
    cwd: str
    used: float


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


def open_window(claude: str, env: dict[str, str], session: str) -> dict | None:
    """The live Claude Code window or background session that holds this session."""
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
        return None
    return next(
        (s for s in live if s.get("sessionId") == session and s.get("pid")), None
    )


def ago(moment: float) -> str:
    minutes = int((time.time() - moment) / 60)
    if minutes < 60:  # noqa: PLR2004
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago" if hours < 48 else f"{hours // 24}d ago"  # noqa: PLR2004
