"""A run of a task, with a stand-in for Claude that calls the real gate."""

import os
import subprocess
import sys
import textwrap
import threading
import time
from types import SimpleNamespace

import pytest

from ghost import session
from ghost.paths import StatePaths
from ghost.settings import get_settings
from ghost.sharing import chats, gate, line, needs, processes

COMMAND = "ghost web read hh.uz"
CLAUDE = textwrap.dedent(
    """
    import json, os, subprocess, sys, time
    def say(kind, **block):
        body = {"type": kind, "message": {"content": [block]}}
        print(json.dumps(body), flush=True)
    sys.stdin.readline()
    args = {"command": "ghost web read hh.uz"}
    say("assistant", type="tool_use", id="t1", name="Bash", input=args)
    call = {"tool_name": "Bash", "tool_input": args, "tool_use_id": "t1", "cwd": "/"}
    env = {**os.environ, "CLAUDE_PID": str(os.getpid())}
    hook = [sys.executable, "-I", "-m", "ghost.sharing.gate", "take"]
    subprocess.run(hook, input=json.dumps(call), text=True, env=env, check=True)
    time.sleep(0.5)
    say("user", type="tool_result", tool_use_id="t1", content="ok")
    time.sleep(float(os.environ["AFTER"]))
    print(json.dumps({"type": "result", "result": "read", "session_id": "s1"}))
    """
)


@pytest.fixture
def state():
    found = StatePaths(get_settings().STATE_DIR)
    found.ensure()
    return found


@pytest.fixture
def other(state):
    """Another chat that has the browser."""
    proc = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    call = {"tool_name": "Bash", "tool_input": {"command": COMMAND}}
    env = {chats.CLAUDE: str(proc.pid), chats.TITLE: "Shop"}
    assert gate.take({**call, "tool_use_id": "other", "cwd": "/"}, env) == ""
    yield proc
    proc.kill()
    proc.wait()
    proc.stdin.close()


def run(state, tmp_path, after="0"):
    script = tmp_path / "claude.py"
    script.write_text(CLAUDE)
    step = state.activity / "k1"
    return session.run(
        [sys.executable, str(script)],
        prompt="read it",
        cwd=str(tmp_path),
        env={**os.environ, chats.TITLE: "Ghost", chats.STEP: str(step), "AFTER": after},
        paths=state,
        key="k1",
        project="ghost",
        live=False,
        activity_file=step,
    )


def until(is_true):
    deadline = time.monotonic() + 15
    while not is_true():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.02)


def in_background(state, tmp_path, **kwargs):
    found = []
    thread = threading.Thread(
        target=lambda: found.append(run(state, tmp_path, **kwargs))
    )
    thread.start()
    until(lambda: line.waiting(state.line) == {"t1"})
    return thread, found


def test_the_task_waits_says_so_and_goes_on_by_itself(state, tmp_path, other):
    thread, found = in_background(state, tmp_path)
    step = state.activity / "k1"
    until(lambda: step.read_text() == "waiting for the browser, Shop is using it")
    line.end(state.line, "other", keep=needs.keep)
    thread.join(15)
    assert found[0].text == "read"


def test_stop_works_while_the_task_waits(state, tmp_path, other):
    thread, found = in_background(state, tmp_path)
    started = time.monotonic()
    state.interrupt_flag.touch()
    thread.join(15)
    assert found[0].interrupted
    assert time.monotonic() - started < session.INTERRUPT_GRACE / 4
    until(lambda: line.waiting(state.line) == set() or _look(state))
    assert other.poll() is None


def _look(state):
    """The next chat that looks at the line sweeps the stopped one out of it."""
    me = processes.of(os.getpid())
    ticket = line.Ticket(line.Chat("next", me), line.Use("next", me), me)
    tool = needs.hidden_browser(get_settings().WEB_PROFILE)
    line.take(state.line, tool, ticket, on_wait=lambda _: None, limit=0)
    return line.waiting(state.line) == set()


def test_the_browser_is_free_again_before_the_task_has_ended(state, tmp_path):
    thread = threading.Thread(target=run, args=(state, tmp_path), kwargs={"after": "6"})
    thread.start()
    tool = state.line / f"{needs.hidden_browser(get_settings().WEB_PROFILE)}.json"
    until(lambda: tool.exists() and '"t1"' in tool.read_text())
    until(lambda: '"t1"' not in tool.read_text())
    assert thread.is_alive()
    thread.join(15)


def test_the_wait_does_not_count_as_a_stuck_command(paths, monkeypatch):
    monkeypatch.setattr(line, "waiting", lambda _folder: {"t1"})
    live = SimpleNamespace(paths=paths, tools={"t1": 0.0})
    assert session._is_in_line(live)
    assert time.time() - live.tools["t1"] < 5
    live.tools["t2"] = 0.0
    assert not session._is_in_line(live)
    assert live.tools["t2"] == 0.0
