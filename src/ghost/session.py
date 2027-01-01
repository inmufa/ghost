"""One claude process: streaming input, live messages and safe interrupts."""

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from ghost import activity, inbox
from ghost.paths import StatePaths
from ghost.sharing import line, needs

TIMEOUT_SECONDS = 3 * 60 * 60
POLL_SECONDS = 1.0
INTERRUPT_GRACE = 60
TOOL_LIMIT = 15 * 60
TOOL_SHELL = "shell-snapshots"
USAGE_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
)


@dataclass
class Outcome:
    text: str = ""
    error: bool = False
    session: str = ""
    tokens: int = 0
    window: int = 0
    usage: dict = field(default_factory=dict)
    interrupted: bool = False
    timed_out: bool = False
    denials: list = field(default_factory=list)


@dataclass
class _Live:
    proc: subprocess.Popen
    paths: StatePaths
    key: str
    project: str
    live: bool
    tools: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    closed: bool = False
    interrupted: bool = False
    unacked: list = field(default_factory=list)

    def feed(self, entry: dict) -> None:
        self.unacked.append(entry)
        self.send(entry["text"])

    def send(self, text: str) -> None:
        line = {"type": "user", "message": {"role": "user", "content": text}}
        with self.lock:
            if self.closed:
                return
            try:
                self.proc.stdin.write(json.dumps(line) + "\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError):
                self.closed = True

    def close(self) -> None:
        with self.lock:
            if not self.closed:
                self.closed = True
                try:
                    self.proc.stdin.close()
                except OSError:
                    return


def _is_in_line(live: _Live) -> bool:
    """Every open call waits for a shared tool; the wait is not the tool's own time."""
    waiting = line.waiting(live.paths.line) & set(live.tools)
    for tool in waiting:
        live.tools[tool] = time.time()
    return bool(waiting) and len(waiting) == len(live.tools)


def _interrupt_due(live: _Live) -> bool:
    flag = live.paths.interrupt_flag
    if not flag.exists():
        return False
    try:
        waited = time.time() - flag.stat().st_mtime
    except OSError:
        return False
    return not live.tools or _is_in_line(live) or waited > INTERRUPT_GRACE


def _children(pid: int) -> dict[int, str]:
    """Direct children of a process with their command lines (Linux and macOS)."""
    listed = subprocess.run(
        ["ps", "-axo", "pid=,ppid=,command="],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    found = {}
    for row in listed.stdout.splitlines():
        child, parent, command = (*row.split(maxsplit=2), "")[:3]
        if parent == str(pid):
            found[int(child)] = command
    return found


def _cut_stuck_tool(live: _Live) -> None:
    """End a shell command that ran past TOOL_LIMIT; the session itself goes on."""
    started = min(live.tools.values(), default=time.time())
    if time.time() - started < TOOL_LIMIT:
        return
    for child, command in _children(live.proc.pid).items():
        if TOOL_SHELL in command:
            with contextlib.suppress(ProcessLookupError):
                os.kill(child, signal.SIGTERM)
    live.tools.clear()


def _feed(live: _Live) -> None:
    """Feed inbox messages and honour interrupts, at tool boundaries only."""
    while live.proc.poll() is None:
        if _interrupt_due(live):
            live.interrupted = True
            live.paths.interrupt_flag.unlink(missing_ok=True)
            os.kill(live.proc.pid, signal.SIGTERM)
            return
        if live.tools:
            _is_in_line(live)
        _cut_stuck_tool(live)
        if live.live and not live.closed and not live.tools:
            for entry in inbox.take(live.paths):
                live.feed(entry)
        time.sleep(POLL_SECONDS)


def _track_tools(live: _Live, event: dict) -> None:
    content = (event.get("message") or {}).get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use":
            live.tools[block.get("id")] = time.time()
        elif block.get("type") == "tool_result":
            live.tools.pop(block.get("tool_use_id"), None)
            line.end(live.paths.line, str(block.get("tool_use_id")), keep=needs.keep)


def _ack(live: _Live, event: dict) -> None:
    content = (event.get("message") or {}).get("content")
    if isinstance(content, list):
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    for entry in live.unacked:
        if entry["text"] == content:
            live.unacked.remove(entry)
            return


def _on_result(live: _Live, event: dict, out: Outcome) -> None:
    text = str(event.get("result") or "").strip()
    out.text = "\n\n".join(part for part in (out.text, text) if part)
    out.error = bool(event.get("is_error"))
    out.session = str(event.get("session_id") or out.session)
    seen = {item.get("tool_use_id") for item in out.denials}
    out.denials += [
        item
        for item in event.get("permission_denials") or []
        if item.get("tool_use_id") not in seen
    ]
    raw = event.get("usage") or {}
    for name in USAGE_FIELDS:
        out.usage[name] = out.usage.get(name, 0) + int(raw.get(name) or 0)
    out.usage["cost"] = max(
        out.usage.get("cost", 0.0), float(event.get("total_cost_usd") or 0)
    )
    out.usage["turns"] = out.usage.get("turns", 0) + int(event.get("num_turns") or 0)
    out.window = activity.window_of(json.dumps(event)) or out.window
    if not live.live:
        live.close()
        return
    if live.unacked:
        return
    late = inbox.close_live(live.paths)
    if not late:
        live.close()
        return
    inbox.open_live(live.paths, live.key, live.project)
    for entry in late:
        live.feed(entry)


def log_steps(activity_file: Path | None, event: dict) -> None:
    if not activity_file:
        return
    entries = activity.entries_of(event)
    if entries:
        with activity_file.with_name(activity_file.name + ".log").open("a") as log:
            log.writelines(json.dumps(entry) + "\n" for entry in entries)
    if label := activity.of_event(event):
        activity_file.write_text(label)


def _event(line: str) -> dict:
    """A stream event; notices carry `message` as plain text, which nothing reads."""
    try:
        event = json.loads(line)
    except ValueError:
        return {}
    if not isinstance(event, dict):
        return {}
    if not isinstance(event.get("message", {}), dict):
        del event["message"]
    return event


def _keep_awake(pid: int) -> None:
    """While a task runs, a Mac on its charger does not sleep."""
    if sys.platform == "darwin":
        subprocess.Popen(  # noqa: S603
            ["caffeinate", "-s", "-w", str(pid)],  # noqa: S607
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def run(  # noqa: PLR0913
    command: list[str],
    *,
    prompt: str,
    cwd: str,
    env: dict[str, str],
    paths: StatePaths,
    key: str,
    project: str,
    live: bool,
    activity_file: Path | None = None,
) -> Outcome:
    errors = tempfile.TemporaryFile(mode="w+")  # noqa: SIM115 - closed in finally
    proc = subprocess.Popen(  # noqa: S603
        [
            *command,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--replay-user-messages",
        ],
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=errors,
        text=True,
        env=env,
    )
    _keep_awake(proc.pid)
    state = _Live(proc=proc, paths=paths, key=key, project=project, live=live)
    if live:
        inbox.open_live(paths, key, project)
    state.send(prompt)
    out = Outcome()
    timer = threading.Timer(TIMEOUT_SECONDS, proc.kill)
    timer.start()
    feeder = threading.Thread(target=_feed, args=(state,), daemon=True)
    feeder.start()
    try:
        _read(state, out, activity_file)
        proc.wait()
        out.timed_out = not timer.is_alive()
    finally:
        timer.cancel()
        state.close()
        proc.stdout.close()
        errors.seek(0)
        failure = errors.read()
        errors.close()
    out.interrupted = state.interrupted
    inbox.put_back(paths, state.unacked)
    if not out.text and not out.session:
        out.text, out.error = failure, True
    return out


def _read(state: _Live, out: Outcome, activity_file: Path | None) -> None:
    for raw in state.proc.stdout:
        event = _event(raw)
        if event.get("type") == "result":
            _on_result(state, event, out)
            continue
        if event.get("isReplay"):
            _ack(state, event)
            continue
        _track_tools(state, event)
        if tokens := activity.context_of(event):
            out.tokens = tokens
        log_steps(activity_file, event)
