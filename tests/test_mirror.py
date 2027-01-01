import json
from types import SimpleNamespace

import pytest

from ghost import chat, live, mirror, saved, slots, transcripts

SESSION = "s1"


@pytest.fixture
def window(paths):
    """An open, linked window of a task."""
    folder = paths.live / SESSION
    folder.mkdir(parents=True)
    (folder / "alive.json").write_text("{}")
    saved.create(paths, "shop")
    chat.bind(paths, "shop", "main", SESSION)
    return SimpleNamespace(folder=folder)


def _step(tool, **args):
    block = {"type": "tool_use", "name": tool, "input": args}
    event = {"type": "assistant", "message": {"content": [block]}}
    return json.dumps(event) + "\n"


def test_keys_are_hidden_but_names_stay():
    text = "use key abcd1234efgh5678ijkl9012 in src/ghost/very_long_module_name_here.py"
    found = mirror.redact(text)
    assert "abcd1234efgh" not in found
    assert "very_long_module_name_here.py" in found


def test_only_listening_windows_are_followed(window, paths):
    assert mirror.linked_tasks(paths) == [("shop", "main", SESSION)]
    (window.folder / "alive.json").unlink()
    assert mirror.linked_tasks(paths) == []


def test_a_tail_waits_for_whole_lines_and_skips_helpers(tmp_path):
    file = tmp_path / "s.jsonl"
    file.write_text("")
    tail = transcripts.Tail(file)
    line = _step("Read", file_path="a.py")
    file.write_text(line + line[:20])
    assert len(tail.events()) == 1
    helper = json.dumps({**json.loads(line), "isSidechain": True}) + "\n"
    file.write_text(line + line + helper)
    assert len(tail.events()) == 1


def test_a_telegram_run_in_a_window_reports_its_steps(paths, monkeypatch):
    monkeypatch.setattr(live, "POLL", 0.01)
    folder = paths.live / SESSION
    (folder / "out").mkdir(parents=True)
    (folder / "alive.json").write_text("{}")
    polls = []

    def poll():
        polls.append(1)
        for file in (folder / "in").glob("*.json"):
            file.unlink()
            answer = {"answer": "ok", "reason": "answer"}
            (folder / "out" / file.name).write_text(json.dumps(answer))

    out = live.run(
        slots.scoped(paths, "shop"),
        SESSION,
        key="k",
        project="shop",
        prompt="x",
        on_waiting=lambda: None,
        on_poll=poll,
    )
    assert out.text == "ok"
    assert polls
