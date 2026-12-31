import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ghost import offers, refusals, runner, saved
from ghost.bot import delivery
from ghost.bot.callbacks import AllowCb
from ghost.bot.handlers import refusals as handler


def _bash(command):
    return {
        "tool_name": "Bash",
        "tool_use_id": command,
        "tool_input": {"command": command},
    }


@pytest.fixture
def refused(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    saved.create(paths, "flat")
    saved.update(paths, "flat", topic=7)
    refusals.keep(paths, "flat", [_bash("rm <old>.txt")])
    return offers.unannounced(paths.refused)[0]["key"]


def _query():
    return SimpleNamespace(answer=AsyncMock(), message=None)


async def test_the_step_is_shown_once_and_escaped(paths, settings_for, refused):
    bot = SimpleNamespace(send_message=AsyncMock())
    await delivery.announce_refused(bot, settings_for(paths), paths)
    await delivery.announce_refused(bot, settings_for(paths), paths)
    bot.send_message.assert_awaited_once()
    assert "rm &lt;old&gt;.txt" in str(bot.send_message.await_args)


async def test_allow_runs_the_exact_step_only_once(paths, refused):
    query, data = _query(), AllowCb(action="yes", task="flat", key=refused)
    await handler.decide(query, data, None, paths)
    await handler.decide(query, data, None, paths)
    said = [call.args[0] for call in query.answer.await_args_list]
    assert said == ["Allowed, running", "This one is no longer open"]
    [run] = paths.runs.glob("*.json")
    assert json.loads(run.read_text())["allow"] == ["rm <old>.txt"]


async def test_skip_runs_nothing(paths, refused):
    data = AllowCb(action="no", task="flat", key=refused)
    await handler.decide(_query(), data, None, paths)
    assert not list(paths.runs.glob("*.json"))
    assert refusals.approve(paths, "flat", refused) is None


def test_an_old_button_does_not_approve_a_newer_step(paths, refused):
    refusals.keep(paths, "flat", [_bash("rm other.txt")])
    assert refusals.approve(paths, "flat", refused) is None


def test_pushes_and_steps_too_long_to_show_are_not_offered():
    found = refusals.steps(
        [_bash("git -C x push"), _bash("x" * 3000), _bash("ls"), _bash("ls")]
    )
    assert [step["text"] for step in found] == ["ls"]


def test_a_wildcard_never_becomes_a_rule():
    assert refusals.rules(["rm *.log", "ls"]) == ["Bash(ls)"]


def test_the_button_fits_telegram_for_the_longest_task_name():
    data = AllowCb(action="yes", task="x" * saved.SLUG_LIMIT, key="1" * 8)
    assert len(data.pack().encode()) <= 64
