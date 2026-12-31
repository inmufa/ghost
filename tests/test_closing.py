from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest

from ghost import chat, closing, runner, saved, transcripts
from ghost.adopt import adopt
from ghost.bot import topics
from ghost.bot.handlers import controls


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    item = saved.create(paths, "flat")
    saved.update(paths, "flat", topic=7)
    chat.bind(paths, "flat", "main", "abc")
    paths.topics_on.touch()
    return item


def _bot():
    topic = SimpleNamespace(message_thread_id=70)
    return SimpleNamespace(
        send_message=AsyncMock(),
        create_forum_topic=AsyncMock(return_value=topic),
        delete_forum_topic=AsyncMock(),
    )


async def test_close_removes_the_topic_and_new_work_brings_it_back(
    paths, settings_for, flat
):
    bot, settings = _bot(), settings_for(paths)
    message = SimpleNamespace(
        text="/close",
        message_thread_id=7,
        chat=SimpleNamespace(id=5),
        answer=AsyncMock(),
    )
    await controls.close_task(message, bot, paths)
    assert "message_thread_id" not in bot.send_message.await_args.kwargs
    await topics.sync(bot, settings, paths)
    await topics.sync(bot, settings, paths)
    bot.delete_forum_topic.assert_awaited_once_with(settings.REPORT_CHAT_ID, 7)
    assert topics.of(paths, "flat") is None
    assert chat.session(paths, "flat", "main") == "abc"
    runner.launch(paths, {"source": "bot", "text": "again"}, "flat")
    await topics.sync(bot, settings, paths)
    assert topics.of(paths, "flat") == 70


async def test_a_topic_that_is_already_gone_does_not_block_closing(
    paths, settings_for, flat
):
    bot = _bot()
    gone = TelegramBadRequest(method=None, message="TOPIC_ID_INVALID")
    bot.delete_forum_topic.side_effect = gone
    closing.close(paths, "flat")
    await topics.sync(bot, settings_for(paths), paths)
    assert topics.of(paths, "flat") is None


def test_a_task_with_work_stays_open(paths, flat):
    runner.launch(paths, {"source": "bot", "text": "x"}, "flat")
    with pytest.raises(ValueError, match="still has work"):
        closing.close(paths, "flat")
    assert not saved.get(paths, "flat").archived


def test_a_session_joins_the_unused_task_of_its_folder(
    paths, tmp_path, flat, monkeypatch
):
    repo = tmp_path / "shop"
    repo.mkdir()
    saved.create(paths, "shop", repo=str(repo))
    monkeypatch.setattr(transcripts, "find", lambda *_: tmp_path / "file")
    monkeypatch.setattr(
        transcripts,
        "read",
        lambda file: transcripts.Transcript("s1", "Shop work", str(repo), 0),
    )
    assert adopt(paths, tmp_path, "main", "s1").slug == "shop"
    assert chat.session(paths, "shop", "main") == "s1"
    assert adopt(paths, tmp_path, "main", "s2").slug == "shop-work"
