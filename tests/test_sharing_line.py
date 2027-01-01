import os
import signal
import subprocess
import sys
import threading
import time

import pytest

from ghost.sharing import line, processes

NEVER = 60


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(line, "POLL", 0.02)


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "line"


@pytest.fixture
def child():
    """Real processes that stand for other chats."""
    started = []

    def start():
        proc = subprocess.Popen(
            [sys.executable, "-c", "input()"], stdin=subprocess.PIPE
        )
        started.append(proc)
        return proc

    yield start
    for proc in started:
        proc.kill()
        proc.wait()
        proc.stdin.close()


def ticket(name, pid, use=""):
    process = processes.of(pid)
    chat = line.Chat(name, process)
    return line.Ticket(chat, line.Use(use or name, process), processes.of(os.getpid()))


def take(folder, one, tool="browser", limit=NEVER, heard=None):
    told = [] if heard is None else heard
    return line.take(folder, tool, one, on_wait=told.append, limit=limit)


def end(folder, use, keep=0):
    line.end(folder, use, keep=lambda _: keep)


def in_background(folder, one, done, **kwargs):
    def wait():
        if take(folder, one, **kwargs):
            done.append(one.chat.name)

    thread = threading.Thread(target=wait, daemon=True)
    thread.start()
    return thread


def until(is_true):
    deadline = time.monotonic() + 10
    while not is_true():
        assert time.monotonic() < deadline, "it never happened"
        time.sleep(0.01)


def test_two_at_once_the_second_waits_and_goes_on_by_itself(folder, child):
    first, second = ticket("one", child().pid), ticket("two", child().pid)
    heard, done = [], []
    assert take(folder, first)
    waiting = in_background(folder, second, done, heard=heard)
    until(lambda: heard)
    assert heard[0] == "one"
    assert line.waiting(folder) == {"two"}
    assert done == []
    end(folder, "one")
    waiting.join(10)
    assert done == ["two"]
    assert line.waiting(folder) == set()


def test_only_one_of_many_gets_a_free_tool(folder, child):
    tickets = [ticket(str(number), child().pid) for number in range(6)]
    done = []
    threads = [in_background(folder, one, done, limit=0.3) for one in tickets]
    for thread in threads:
        thread.join(10)
    assert len(done) == 1


def test_first_come_first_served(folder, child):
    assert take(folder, ticket("holder", child().pid))
    done, names = [], ["a", "b", "c"]
    threads = []
    for name in names:
        threads.append(in_background(folder, ticket(name, child().pid), done))
        until(lambda name=name: name in line.waiting(folder))
    end(folder, "holder")
    for count, name in enumerate(names, 1):
        until(lambda count=count: len(done) == count)
        assert done[-1] == name
        end(folder, name)
    for thread in threads:
        thread.join(10)


@pytest.mark.parametrize("how", [signal.SIGKILL, signal.SIGTERM])
def test_a_holder_that_crashes_or_is_stopped_frees_the_tool(folder, child, how):
    holder = child()
    done = []
    assert take(folder, ticket("gone", holder.pid))
    waiting = in_background(folder, ticket("next", child().pid), done)
    until(lambda: line.waiting(folder))
    holder.send_signal(how)
    waiting.join(10)
    assert done == ["next"]


def test_a_number_given_out_again_is_not_the_old_holder(folder, child):
    proc = child()
    old = line.Chat("old", processes.Process(proc.pid, "some earlier day"))
    use = line.Use("old", old.process)
    take(folder, line.Ticket(old, use, processes.of(os.getpid())))
    assert take(folder, ticket("new", proc.pid), limit=0)


def test_a_chat_stopped_while_it_waits_leaves_the_line(folder, child):
    stopped, done = child(), []
    assert take(folder, ticket("holder", child().pid))
    first = in_background(folder, ticket("stopped", stopped.pid), done)
    until(lambda: "stopped" in line.waiting(folder))
    second = in_background(folder, ticket("after", child().pid), done)
    until(lambda: "after" in line.waiting(folder))
    stopped.kill()
    first.join(10)
    end(folder, "holder")
    second.join(10)
    assert done == ["after"]


def test_a_limit_ends_the_wait_and_leaves_the_line(folder, child):
    assert take(folder, ticket("holder", child().pid))
    assert not take(folder, ticket("late", child().pid), limit=0.05)
    assert line.waiting(folder) == set()


def test_different_tools_do_not_wait_for_each_other(folder, child):
    assert take(folder, ticket("one", child().pid), tool="browser-a", limit=0)
    assert take(folder, ticket("two", child().pid), tool="browser-b", limit=0)


def test_the_same_chat_goes_on_while_others_wait(folder, child):
    pid = child().pid
    assert take(folder, ticket("mine", pid, use="first"))
    in_background(folder, ticket("other", child().pid), [], limit=5)
    until(lambda: line.waiting(folder))
    assert take(folder, ticket("mine", pid, use="second"), limit=0)
    end(folder, "first")
    assert not take(folder, ticket("third", child().pid), limit=0)


def test_a_series_of_steps_is_not_split(folder, child):
    pid = child().pid
    assert take(folder, ticket("series", pid, use="look"))
    end(folder, "look", keep=NEVER)
    assert not take(folder, ticket("other", child().pid), limit=0)
    assert take(folder, ticket("series", pid, use="click"), limit=0)
    end(folder, "click", keep=NEVER)
    line.end_all(folder, processes.of(pid))
    assert take(folder, ticket("other", child().pid), limit=0)


def test_a_use_that_lost_its_end_does_not_hold_for_ever(folder, child, monkeypatch):
    assert take(folder, ticket("lost", child().pid))
    monkeypatch.setattr(line, "LOST", -1)
    assert take(folder, ticket("next", child().pid), limit=0)


def test_a_program_keeps_the_tool_after_its_chat_has_ended(folder, child):
    chat, program = child(), child()
    use = line.Use("program", processes.of(program.pid), ends_itself=True)
    owner = line.Chat("ended", processes.of(chat.pid))
    assert take(folder, line.Ticket(owner, use, processes.of(program.pid)))
    line.end_all(folder, owner.process)
    chat.kill()
    chat.wait()
    assert not take(folder, ticket("next", child().pid), limit=0)
    program.kill()
    program.wait()
    assert take(folder, ticket("next", child().pid), limit=0)


def test_a_damaged_file_counts_as_free(folder, child):
    folder.mkdir()
    (folder / "browser.json").write_text('{"holder": 3')
    assert take(folder, ticket("one", child().pid), limit=0)
