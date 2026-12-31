from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest

from ghost import cli, pushes, runner, saved, service, slots
from ghost.bot import delivery, topics
from ghost.bot.stack import address, resolve
from ghost.projects import load_projects


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    item = saved.create(paths, "flat")
    saved.update(paths, "flat", topic=7)
    paths.bot_name.write_text("my_bot")
    return item


def _bot():
    sent = SimpleNamespace(message_id=1, chat=SimpleNamespace(id=5))
    topic = SimpleNamespace(message_thread_id=70)
    return SimpleNamespace(
        send_message=AsyncMock(return_value=sent),
        create_forum_topic=AsyncMock(return_value=topic),
    )


async def test_every_task_gets_one_topic(paths, settings_for, flat):
    bot = _bot()
    await topics.sync(bot, settings_for(paths), paths)
    assert not bot.create_forum_topic.await_count
    paths.topics_on.touch()
    await topics.sync(bot, settings_for(paths), paths)
    count = bot.create_forum_topic.await_count
    assert count == len(load_projects(settings_for(paths).projects_file))
    await topics.sync(bot, settings_for(paths), paths)
    assert bot.create_forum_topic.await_count == count
    assert topics.of(paths, "flat") == 7
    assert topics.link(paths, "flat") == "https://t.me/my_bot/7"
    assert topics.link(paths, slots.GENERAL) == ""


async def test_a_deleted_topic_does_not_lose_the_message(paths, flat):
    bot = _bot()
    gone = TelegramBadRequest(method=None, message="message thread not found")
    bot.send_message.side_effect = [gone, SimpleNamespace(message_id=2)]
    await topics.post(bot, paths, 5, "flat", "hi")
    assert "message_thread_id" not in bot.send_message.await_args.kwargs
    assert topics.of(paths, "flat") is None


def test_a_message_in_a_topic_goes_to_its_task(paths, settings_for, flat):
    projects = load_projects(settings_for(paths).projects_file)
    here = SimpleNamespace(message_thread_id=7, reply_to_message=None)
    main = SimpleNamespace(message_thread_id=None, reply_to_message=None)
    assert address(paths, here, "kigo is far", projects) == (None, "kigo is far")
    assert resolve(paths, here, None) == "flat"
    assert address(paths, main, "kigo fix it", projects) == ("kigo", "fix it")
    assert resolve(paths, main, None) == slots.GENERAL


async def test_the_report_carries_the_push_button(
    paths, settings_for, flat, monkeypatch
):
    monkeypatch.setattr(delivery, "footer", lambda slot: "")
    waiting = [{"repo": "/r", "branch": "feat/x", "head": "1"}]
    monkeypatch.setattr(pushes, "waiting", lambda *_: waiting)
    delivery.outbox.put(paths, "done", slot="flat")
    bot = _bot()
    await delivery.deliver_outbox(bot, settings_for(paths), paths)
    sent = bot.send_message.await_args.kwargs
    assert sent["message_thread_id"] == 7
    assert "feat/x" in sent["reply_markup"].inline_keyboard[0][0].text


async def test_a_run_from_the_terminal_is_shown_in_its_topic(
    paths, settings_for, flat, monkeypatch
):
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    monkeypatch.setattr(delivery, "track", lambda *_: None)
    runner.launch(paths, {"source": "cli", "text": "look again"}, "flat")
    bot = _bot()
    await delivery.announce_started(bot, settings_for(paths), paths)
    first = bot.send_message.await_args_list[0]
    assert "look again" in first.args[1]
    assert first.kwargs["message_thread_id"] == 7
    assert not list(paths.started.glob("*.json"))


@pytest.fixture
def terminal(paths, settings_for, monkeypatch):
    launched = []
    monkeypatch.setattr(cli, "Settings", lambda: settings_for(paths))
    monkeypatch.setattr(runner, "spawn_worker", launched.append)
    monkeypatch.delenv("GHOST_RUN_KIND", raising=False)
    monkeypatch.delenv(pushes.ENV, raising=False)

    def call(*words):
        args = cli.parser().parse_args(words)
        return args.func(cli.App(), args)

    call.launched = launched
    return call


def test_terminal_creates_and_runs_a_task(paths, flat, terminal, capsys):
    terminal("new", "tickets", "--kind", "research")
    terminal("run", "tickets", "find", "cheap", "ones", "--level", "hard")
    assert '"level": "hard"' in terminal.launched[0].read_text()
    terminal("run", "expert", "status")
    assert '"project": "e-expert"' in terminal.launched[1].read_text()
    with pytest.raises(ValueError, match="no task"):
        terminal("run", "unknown", "x")
    assert "started: tickets" in capsys.readouterr().out


def test_a_session_cannot_approve_its_own_push(flat, terminal, monkeypatch):
    monkeypatch.setenv("GHOST_RUN_KIND", "owner")
    with pytest.raises(ValueError, match="did not ask"):
        terminal("run", "flat", "push", "--allow-push")
    monkeypatch.setenv(pushes.ENV, "1")
    terminal("run", "flat", "push", "--allow-push")
    assert '"allow_push": true' in terminal.launched[0].read_text()


def test_the_mac_agent_restarts_the_bot_and_spares_running_tasks(tmp_path):
    agent = service.agent("/venv/python", tmp_path / "bot.log")
    assert agent["ProgramArguments"] == ["/venv/python", "-m", "ghost.bot"]
    assert agent["KeepAlive"]
    assert agent["AbandonProcessGroup"]
