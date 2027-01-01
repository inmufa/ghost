"""The line before one shared tool: first come, first served.

A tool has a small file with who holds it and who waits. Each of them is tied to a
living process, so a chat that ends, crashes or is stopped leaves by itself.
"""

import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from ghost import filelock, files
from ghost.sharing.processes import Process

POLL = 1.0
# No command of a chat runs longer, so a use this old has lost its end.
LOST = 20 * 60


@dataclass(frozen=True)
class Chat:
    name: str
    process: Process


@dataclass(frozen=True)
class Use:
    """One call of the tool; `by` is the process that is alive as long as the call."""

    id: str
    by: Process
    at: float = 0.0
    ends_itself: bool = False

    @property
    def is_on(self) -> bool:
        is_lost = not self.ends_itself and time.time() - self.at > LOST
        return not is_lost and self.by.is_alive


@dataclass
class Holder:
    chat: Chat
    uses: list[Use] = field(default_factory=list)
    kept_until: float = 0.0

    @property
    def is_on(self) -> bool:
        if any(use.is_on for use in self.uses):
            return True
        return self.kept_until > time.time() and self.chat.process.is_alive


@dataclass(frozen=True)
class Ticket:
    chat: Chat
    use: Use
    waiter: Process

    @property
    def is_on(self) -> bool:
        return self.waiter.is_alive and self.chat.process.is_alive


@dataclass
class State:
    holder: Holder | None = None
    queue: list[Ticket] = field(default_factory=list)


def _chat(raw: dict) -> Chat:
    return Chat(raw["name"], Process(**raw["process"]))


def _use(raw: dict) -> Use:
    return Use(**{**raw, "by": Process(**raw["by"])})


def _load(file: Path) -> State:
    """A file that cannot be read counts as a free tool, never as a stuck one."""
    try:
        raw = json.loads(file.read_text())
        held = raw["holder"]
        holder = held and Holder(
            _chat(held["chat"]), [_use(one) for one in held["uses"]], held["kept_until"]
        )
        queue = [
            Ticket(_chat(one["chat"]), _use(one["use"]), Process(**one["waiter"]))
            for one in raw["queue"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        return State()
    return State(holder, queue)


@contextmanager
def _editing(file: Path) -> Iterator[State]:
    file.parent.mkdir(parents=True, exist_ok=True)
    with filelock.held(file):
        state = _load(file)
        before = asdict(state)
        state.queue = [ticket for ticket in state.queue if ticket.is_on]
        if state.holder and not state.holder.is_on:
            state.holder = None
        yield state
        if asdict(state) != before:
            files.write_json(file, asdict(state))


def _file(folder: Path, tool: str) -> Path:
    return folder / f"{tool}.json"


def _enter(file: Path, ticket: Ticket) -> str:
    """Empty when the tool is ours now, else the name of the chat to wait for."""
    with _editing(file) as state:
        holder = state.holder
        others = [one for one in state.queue if one.use.id != ticket.use.id]
        is_ours = holder is not None and holder.chat.process == ticket.chat.process
        is_next = not state.queue or state.queue[0].use.id == ticket.use.id
        started = replace(ticket.use, at=time.time())
        if is_ours:
            holder.uses.append(started)
        elif holder is None and is_next:
            state.holder = Holder(ticket.chat, [started])
        else:
            if len(others) == len(state.queue):
                state.queue.append(ticket)
            return holder.chat.name if holder else state.queue[0].chat.name
        state.queue = others
        return ""


def take(
    folder: Path,
    tool: str,
    ticket: Ticket,
    *,
    on_wait: Callable[[str], None],
    limit: float = float("inf"),
) -> bool:
    """Wait for our turn; False when the limit passed or the chat has ended.

    `on_wait` hears who is ahead at every look, as that may change meanwhile.
    """
    file, deadline = _file(folder, tool), time.monotonic() + limit
    while ahead := _enter(file, ticket):
        if time.monotonic() > deadline or not ticket.chat.process.is_alive:
            _leave(file, ticket)
            return False
        on_wait(ahead)
        time.sleep(POLL)
    return True


def _leave(file: Path, ticket: Ticket) -> None:
    with _editing(file) as state:
        state.queue = [one for one in state.queue if one.use.id != ticket.use.id]


def _tools(folder: Path) -> list[Path]:
    return sorted(folder.glob("[!.]*.json"))


def end(folder: Path, use_id: str, *, keep: Callable[[str], float]) -> None:
    """The call is over; `keep` is how long its chat may come back to the tool."""
    for file in _tools(folder):
        if use_id not in file.read_text():
            continue
        with _editing(file) as state:
            holder = state.holder
            if holder and any(use.id == use_id for use in holder.uses):
                holder.uses = [use for use in holder.uses if use.id != use_id]
                holder.kept_until = time.time() + keep(file.stem)
            if holder and not holder.is_on:
                state.holder = None


def end_all(folder: Path, process: Process) -> None:
    """The chat has finished its turn and needs none of its tools any more."""
    for file in _tools(folder):
        with _editing(file) as state:
            if state.holder and state.holder.chat.process == process:
                mine = [use for use in state.holder.uses if use.ends_itself]
                state.holder.uses, state.holder.kept_until = mine, 0.0
                state.holder = state.holder if mine else None


def waiting(folder: Path) -> set[str]:
    """The calls that stand in a line now."""
    return {ticket.use.id for file in _tools(folder) for ticket in _load(file).queue}
