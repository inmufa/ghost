"""Work inside a session that is open in a window, through its ghost-link add-on.

The add-on and Ghost share a folder per session: `in/` holds messages for the session,
`out/` its answers under the same names, and `alive.json` is rewritten while it listens.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

from ghost import inbox, keys
from ghost.paths import StatePaths
from ghost.session import TIMEOUT_SECONDS, Outcome

FRESH = 10
GONE = 30
WAITING = 15
POLL = 1.0


def _folder(paths: StatePaths, session: str) -> Path:
    return paths.live / session


def _age(file: Path) -> float:
    try:
        return time.time() - file.stat().st_mtime
    except OSError:
        return float("inf")


def is_linked(paths: StatePaths, session: str) -> bool:
    return bool(session) and _age(_folder(paths, session) / "alive.json") < FRESH


def remote_sessions(paths: StatePaths) -> list[str]:
    """Listening sessions that the owner also uses through Remote Control."""
    found = []
    for file in paths.live.glob("*/alive.json"):
        if _age(file) >= FRESH:
            continue
        try:
            remote = json.loads(file.read_text()).get("remote")
        except (OSError, ValueError):
            continue
        if remote:
            found.append(file.parent.name)
    return found


def claim_remote(paths: StatePaths, session: str) -> bool:
    """True once per session, so one the owner let go is not taken again."""
    try:
        (_folder(paths, session) / "taken").touch(exist_ok=False)
    except FileExistsError:
        return False
    return True


def _send(folder: Path, text: str) -> str:
    name = f"{keys.new()}.json"
    (folder / "in").mkdir(parents=True, exist_ok=True)
    staging = folder / "in" / f"{name}.tmp"
    staging.write_text(json.dumps({"text": text}, ensure_ascii=False))
    staging.rename(folder / "in" / name)
    return name


def _take(folder: Path, name: str) -> dict | None:
    try:
        answer = json.loads((folder / "out" / name).read_text())
    except (OSError, ValueError):
        return None
    (folder / "out" / name).unlink()
    return answer


def _withdraw(folder: Path, names: set[str]) -> None:
    for name in names:
        (folder / "in" / name).unlink(missing_ok=True)


class _Listener:
    """Notices a closed window by watching the heartbeat, also after a Mac's sleep."""

    def __init__(self, folder: Path) -> None:
        self.file = folder / "alive.json"
        self.stamp = 0.0
        self.misses = 0.0

    def is_gone(self) -> bool:
        stamp = self.file.stat().st_mtime if self.file.exists() else 0.0
        self.misses = 0.0 if stamp != self.stamp else self.misses + POLL
        self.stamp = stamp
        return self.misses > GONE


def run(  # noqa: PLR0913
    paths: StatePaths,
    session: str,
    *,
    key: str,
    project: str,
    prompt: str,
    on_waiting: Callable[[], None],
    on_poll: Callable[[], None] = lambda: None,
) -> Outcome:
    """Ask the open session, pass on what the owner adds, return when all is answered."""
    folder = _folder(paths, session)
    out = Outcome(session=session)
    open_names = {_send(folder, prompt)}
    listener = _Listener(folder)
    told = False
    deadline = time.time() + TIMEOUT_SECONDS
    inbox.open_live(paths, key, project)
    while open_names:
        time.sleep(POLL)
        on_poll()
        if paths.interrupt_flag.exists():
            paths.interrupt_flag.unlink(missing_ok=True)
            _withdraw(folder, open_names)
            (folder / "stop").touch()
            out.interrupted = True
            return out
        for name in sorted(open_names):
            if answer := _take(folder, name):
                open_names.discard(name)
                _add(out, answer)
        late = inbox.take(paths) if open_names else inbox.close_live(paths)
        if late and not open_names:
            inbox.open_live(paths, key, project)
        open_names |= {_send(folder, entry["text"]) for entry in late}
        if not told and _waits(folder):
            told = True
            on_waiting()
        out.timed_out = bool(open_names) and time.time() > deadline
        gone = bool(open_names) and listener.is_gone()
        if out.timed_out or gone:
            out.error = out.error or gone
            _withdraw(folder, open_names)
            return out
    return out


def _waits(folder: Path) -> bool:
    """The session has shown the owner a question or a permission for a while."""
    return WAITING < _age(folder / "waiting") < float("inf")


def _add(out: Outcome, answer: dict) -> None:
    text = str(answer.get("answer") or "").strip()
    if text and text not in out.text:
        out.text = "\n\n".join(part for part in (out.text, text) if part)
    out.interrupted = answer.get("reason") == "aborted"
    out.error = answer.get("reason") not in {"answer", "aborted"}
