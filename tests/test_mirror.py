import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ghost import chat, live, mirror, saved, slots, transcripts
from ghost.bot import mirroring

SESSION = "s1"


@pytest.fixture(autouse=True)
def forget():
    mirroring._following.clear()


@pytest.fixture
def window(paths, settings_for, tmp_path):
    """An open, linked window whose task has a topic."""
    config = tmp_path / "config"
    file = config / "projects" / "-p" / f"{SESSION}.jsonl"
    file.parent.mkdir(parents=True)
    file.write_text(_step("Bash", command="old work"))
    folder = paths.live / SESSION
    folder.mkdir(parents=True)
    (folder / "alive.json").write_text("{}")
    saved.create(paths, "shop")
    saved.update(paths, "shop", topic=7)
    chat.bind(paths, "shop", "main", SESSION)
    settings = settings_for(paths)
    settings.ACCOUNTS = {"main": config}
    numbers = iter(range(100, 200))
    bot = AsyncMock()
    bot.send_message.side_effect = lambda *_, **__: SimpleNamespace(
        message_id=next(numbers)
    )

    async def tick():
        await mirroring.follow(bot, settings, paths, "shop", "main", SESSION)

    return SimpleNamespace(folder=folder, file=file, bot=bot, tick=tick)


def _step(tool, **args):
    block = {"type": "tool_use", "name": tool, "input": args}
    event = {"type": "assistant", "message": {"content": [block]}}
    return json.dumps(event) + "\n"


def _turn(window, **fields):
    body = {"id": "t1", "text": "fix the cart", **fields}
    (window.folder / "turn.json").write_text(json.dumps(body))


async def test_typed_work_is_one_message_that_changes_then_the_answer(window, paths):
    _turn(window)
    await window.tick()
    with window.file.open("a") as log:
        log.write(_step("Read", file_path="/x/cart.py"))
    await window.tick()
    assert window.bot.send_message.call_count == 1
    assert "fix the cart" in window.bot.send_message.call_args.args[1]
    shown = window.bot.edit_message_text.call_args.args[0]
    assert "reading cart.py" in shown
    assert "old work" not in shown

    _turn(window, done=True, answer="Fixed.", reason="answer")
    await window.tick()
    await window.tick()
    assert "cart.py" not in window.bot.edit_message_text.call_args.args[0]
    assert window.bot.send_message.call_count == 2
    sent = window.bot.send_message.call_args
    assert "Fixed." in sent.args[1]
    assert sent.kwargs["message_thread_id"] == 7
    assert sent.kwargs["disable_notification"] is True


async def test_a_restarted_bot_goes_on_in_the_same_message(window):
    _turn(window)
    await window.tick()
    with window.file.open("a") as log:
        log.write(_step("Read", file_path="/x/cart.py"))
    mirroring._following.clear()
    await window.tick()
    assert window.bot.send_message.call_count == 1
    assert "cart.py" in window.bot.edit_message_text.call_args.args[0]


async def test_work_sent_from_telegram_is_not_shown_twice(window):
    _turn(window, from_ghost=True)
    await window.tick()
    _turn(window, from_ghost=True, done=True, answer="x", reason="answer")
    await window.tick()
    window.bot.send_message.assert_not_called()


async def test_a_telegram_message_into_typed_work_takes_the_turn_over(window):
    _turn(window)
    await window.tick()
    _turn(window, from_ghost=True, done=True, answer="x", reason="answer")
    await window.tick()
    window.bot.delete_message.assert_awaited_once()
    assert window.bot.send_message.call_count == 1


async def test_a_stopped_turn_says_so(window):
    _turn(window, done=True, answer="", reason="aborted")
    await window.tick()
    assert "stopped" in window.bot.edit_message_text.call_args.args[0]
    assert window.bot.send_message.call_count == 1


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
