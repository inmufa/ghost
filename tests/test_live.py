import json
import os
import threading
import time

import pytest

from ghost import chat, inbox, live, saved, slots, transcripts
from ghost.bot.alerts import steps


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(live, "POLL", 0.01)


def _window(paths, session="s1", *, remote=False):
    folder = paths.live / session
    (folder / "out").mkdir(parents=True)
    (folder / "alive.json").write_text(json.dumps({"remote": remote}))
    return folder


def _addon(folder, answers, count):
    """Plays the add-on: takes each message and writes its answer."""
    seen = []
    until = time.time() + 5
    while len(seen) < count and time.time() < until:
        for file in sorted((folder / "in").glob("*.json")):
            seen.append(json.loads(file.read_text())["text"])
            file.unlink()
            answer = {"answer": answers[len(seen) - 1], "reason": "answer"}
            (folder / "out" / file.name).write_text(json.dumps(answer))
        time.sleep(0.005)
    return seen


def _ask(paths, **extra):
    told = []
    out = live.run(
        slots.scoped(paths, "shop"),
        "s1",
        key="k1",
        project="shop",
        prompt="fix it",
        on_waiting=lambda: told.append(1),
        **extra,
    )
    return out, told


def test_an_open_session_answers_and_hears_later_messages(paths):
    folder = _window(paths)
    scoped = slots.scoped(paths, "shop")
    seen = []

    def play():
        while not list((folder / "in").glob("*.json")):
            time.sleep(0.005)
        inbox.offer(scoped, {"text": "and test it", "project": "shop"})
        seen.extend(_addon(folder, ["fixed", "tested"], 2))

    player = threading.Thread(target=play)
    player.start()
    out, _ = _ask(paths)
    player.join()
    assert seen == ["fix it", "and test it"]
    assert out.text == "fixed\n\ntested"
    assert not out.error
    assert inbox.offer(scoped, {"text": "x", "project": "shop"}) == ""


def test_a_closed_window_is_reported_and_takes_its_message_back(paths, monkeypatch):
    monkeypatch.setattr(live, "GONE", 0.05)
    folder = _window(paths)
    out, _ = _ask(paths)
    assert out.error
    assert not list((folder / "in").glob("*"))


def test_stop_reaches_the_open_session(paths):
    folder = _window(paths)
    slots.scoped(paths, "shop").interrupt_flag.touch()
    out, _ = _ask(paths)
    assert out.interrupted
    assert (folder / "stop").exists()


def test_the_owner_hears_that_the_window_waits_for_them(paths, monkeypatch):
    monkeypatch.setattr(live, "GONE", 0.1)
    folder = _window(paths)
    (folder / "waiting").touch()
    old = time.time() - 60
    os.utime(folder / "waiting", (old, old))
    _, told = _ask(paths)
    assert told == [1]


def test_only_a_fresh_heartbeat_counts(paths):
    folder = _window(paths)
    assert live.is_linked(paths, "s1")
    old = time.time() - 60
    os.utime(folder / "alive.json", (old, old))
    assert not live.is_linked(paths, "s1")
    assert not live.is_linked(paths, "")


async def test_a_remote_control_session_becomes_a_task_once(
    paths, settings_for, tmp_path, monkeypatch
):
    _window(paths, "s1", remote=True)
    _window(paths, "s2")
    monkeypatch.setattr(transcripts, "find", lambda *_: tmp_path / "file")
    monkeypatch.setattr(
        transcripts,
        "read",
        lambda file: transcripts.Transcript("s1", "Flat hunt", str(tmp_path), 0),
    )
    await steps.take_remote(None, settings_for(paths), paths)
    assert list(saved.load(paths)) == ["flat-hunt"]
    chat.drop(paths, "flat-hunt")
    await steps.take_remote(None, settings_for(paths), paths)
    assert list(saved.load(paths)) == ["flat-hunt"]


def test_an_answer_that_never_comes_frees_the_place(paths, monkeypatch):
    folder = _window(paths)
    monkeypatch.setattr(live, "TIMEOUT_SECONDS", 0.05)
    out, _ = _ask(paths)
    assert out.timed_out
    assert not list((folder / "in").glob("*.json"))
