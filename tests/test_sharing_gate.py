import json
import os
import subprocess
import sys
import threading
import time

import pytest

from ghost import chat, files, saved, slots
from ghost.paths import StatePaths
from ghost.settings import get_settings
from ghost.sharing import chats, gate, line, needs, processes, turn


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(line, "POLL", 0.02)


@pytest.fixture
def state():
    found = StatePaths(get_settings().STATE_DIR)
    found.ensure()
    return found


@pytest.fixture
def other():
    """Another chat, alive as long as the test."""
    proc = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    yield proc
    proc.kill()
    proc.wait()
    proc.stdin.close()


def call(command="ghost web read hh.uz", use="call-1", **args):
    return {
        "tool_name": "Bash",
        "tool_input": {"command": command, **args},
        "tool_use_id": use,
        "cwd": "/",
    }


def env_of(pid, title="Shop", step=None):
    found = {chats.CLAUDE: str(pid), chats.TITLE: title}
    return {**found, chats.STEP: str(step)} if step else found


def holder(state):
    (file,) = state.line.glob("browser-*.json")
    return json.loads(file.read_text())["holder"]


def test_a_free_tool_is_taken_and_given_back(state, other):
    assert gate.take(call(), env_of(other.pid)) == ""
    assert holder(state)["chat"]["name"] == "Shop"
    line.end(state.line, "call-1", keep=needs.keep)
    assert holder(state) is None


def test_other_calls_leave_no_trace(state, other):
    assert gate.take(call("git status"), env_of(other.pid)) == ""
    assert list(state.line.iterdir()) == []


def test_the_step_says_what_it_waits_for_and_then_returns(
    state, other, tmp_path, capfd
):
    step = tmp_path / "step"
    step.write_text("reading a page")
    assert gate.take(call(use="first"), env_of(other.pid, "Shop")) == ""
    answer = []
    mine = env_of(os.getpid(), "Ghost", step)
    thread = threading.Thread(
        target=lambda: answer.append(gate.take(call(use="second"), mine))
    )
    thread.start()
    deadline = time.monotonic() + 10
    while "waiting" not in step.read_text() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert step.read_text() == "waiting for the browser, Shop is using it"
    line.end(state.line, "first", keep=needs.keep)
    thread.join(10)
    assert answer == [""]
    assert step.read_text() == "reading a page"
    assert capfd.readouterr().err == "waiting for the browser, Shop is using it\n"


def test_a_wait_that_is_too_long_is_refused_with_a_reason(state, other):
    gate.take(call(use="first"), env_of(other.pid))
    said = gate.take(call(use="second"), env_of(os.getpid()), limit=0)
    assert said.startswith("The browser is still busy")
    assert line.waiting(state.line) == set()


def test_what_was_taken_is_given_back_when_the_rest_is_busy(state, other):
    both = "python -c \"from tg import get_client; get_client('main'); get_client('third')\""
    third = both.replace("get_client('main'); ", "")
    assert gate.take(call(third, "first"), env_of(other.pid)) == ""
    assert gate.take(call(both, "second"), env_of(os.getpid()), limit=0)
    kept = json.loads((state.line / "telegram-main.json").read_text())
    assert kept["holder"] is None


def test_the_background_is_refused_where_nobody_would_keep_the_turn(other):
    command = "python -c 'import telethon'"
    said = gate.take(call(command, run_in_background=True), env_of(other.pid))
    assert "foreground" in said
    assert gate.take(call(run_in_background=True), env_of(other.pid)) == ""


def test_a_broken_line_lets_nobody_in(monkeypatch, other):
    def broken(*_args, **_kwargs):
        msg = "disk full"
        raise OSError(msg)

    monkeypatch.setattr(line, "take", broken)
    assert "disk full" in gate.take(call(), env_of(other.pid))


def test_the_command_answers_in_the_form_claude_code_reads(state, other):
    gate.take(call(use="first"), env_of(other.pid))
    (setting,) = gate.hooks()["PreToolUse"]
    command = setting["hooks"][0]["command"]
    done = subprocess.run(
        [*command.split(), "--limit", "0"],
        input=json.dumps(call(use="second")),
        env={**os.environ, **env_of(os.getpid())},
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    answer = json.loads(done.stdout)["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny"
    assert setting["hooks"][0]["timeout"] > gate.WAIT_LIMIT


def test_a_window_is_called_by_its_task(state, other):
    (state.root / "repo").mkdir()
    saved.create(
        state, "shop", title="Shop site", kind="code", repo=state.root / "repo"
    )
    chat.bind(state, "shop", "main", "session-1")
    env = {chats.CLAUDE: str(other.pid), chats.SESSION: "session-1"}
    assert chats.current(state, env).name == "Shop site"
    assert chats.current(state, {**env, chats.SESSION: "?"}).name == "an open window"


def test_a_window_shows_the_wait_in_the_run_it_works_for(state, other, monkeypatch):
    chat.bind(state, saved.GENERAL, "main", "session-1")
    running = {saved.GENERAL: {"key": "17"}}
    monkeypatch.setattr(slots, "running", lambda _paths: running)
    env = {chats.CLAUDE: str(other.pid), chats.SESSION: "session-1"}
    assert chats.step_file(state, env) == state.activity / "17"
    assert chats.step_file(state, {**env, chats.SESSION: "?"}) is None


def test_outside_claude_the_program_stands_for_itself(state):
    found = chats.current(state, {})
    assert found == line.Chat("the terminal", processes.of(os.getpid()))
    assert chats.current(state, {chats.CLAUDE: "999999"}) == found


def test_a_program_waits_for_its_turn_and_says_so(state, other, capsys, monkeypatch):
    monkeypatch.delenv(chats.CLAUDE, raising=False)
    tool = needs.hidden_browser(get_settings().WEB_PROFILE)
    gate.take(call(use="first"), env_of(other.pid))
    threading.Timer(0.2, lambda: line.end(state.line, "first", keep=needs.keep)).start()
    with turn.held(state, tool):
        assert holder(state)["chat"]["name"] == "the terminal"
    assert holder(state) is None
    assert capsys.readouterr().err.count("waiting for the browser, Shop") == 1


def test_a_program_goes_on_in_the_turn_its_chat_took(state, other, monkeypatch):
    gate.take(call(use="first"), env_of(other.pid))
    monkeypatch.setenv(chats.CLAUDE, str(other.pid))
    with turn.held(state, needs.hidden_browser(get_settings().WEB_PROFILE)):
        assert len(holder(state)["uses"]) == 2


def test_files_of_the_line_are_only_read_when_whole(state):
    files.write_json(state.line / "computer.json", {"holder": None, "queue": []})
    assert line.waiting(state.line) == set()
