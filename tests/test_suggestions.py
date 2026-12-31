from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ghost import runner, saved, suggestions
from ghost.bot import delivery, topics
from ghost.bot.callbacks import SuggestCb
from ghost.bot.handlers import suggestions as handler


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    saved.create(paths, "flat")
    saved.update(paths, "flat", topic=7)
    suggestions.put(paths, "flat", {"source": "bot", "text": "find a flat"})


async def test_a_suggestion_is_shown_once_with_buttons(paths, settings_for, flat):
    bot = SimpleNamespace(send_message=AsyncMock())
    await delivery.announce_suggested(bot, settings_for(paths), paths)
    await delivery.announce_suggested(bot, settings_for(paths), paths)
    bot.send_message.assert_awaited_once()
    sent = bot.send_message.await_args.kwargs
    assert sent["message_thread_id"] == 7
    assert len(sent["reply_markup"].inline_keyboard[0]) == 2


async def test_start_runs_it_only_once(paths, flat):
    key = suggestions.unannounced(paths)[0]["key"]
    query = SimpleNamespace(answer=AsyncMock(), message=None)
    data = SuggestCb(action="start", task="flat", key=key)
    await handler.decide(query, data, None, paths)
    await handler.decide(query, data, None, paths)
    said = [call.args[0] for call in query.answer.await_args_list]
    assert said == ["Starting", "This one is no longer open"]
    assert len(list(paths.runs.glob("*.json"))) == 1


def test_an_answer_in_the_topic_carries_the_brief(paths, flat):
    text = suggestions.absorb(paths, "flat", "only two rooms")
    assert "find a flat" in text
    assert text.endswith("only two rooms")
    assert suggestions.absorb(paths, "flat", "more") == "more"


def test_the_button_fits_telegram_for_the_longest_task_name():
    data = SuggestCb(action="start", task="x" * saved.SLUG_LIMIT, key="1" * 8)
    assert len(data.pack().encode()) <= 64


async def test_a_renamed_task_renames_its_topic(paths, settings_for, flat):
    paths.topics_on.touch()
    topic = SimpleNamespace(message_thread_id=70)
    bot = SimpleNamespace(
        edit_forum_topic=AsyncMock(),
        create_forum_topic=AsyncMock(return_value=topic),
        send_message=AsyncMock(),
    )
    saved.update(paths, "flat", title="House", renamed=True)
    await topics.sync(bot, settings_for(paths), paths)
    await topics.sync(bot, settings_for(paths), paths)
    bot.edit_forum_topic.assert_awaited_once()
    assert bot.edit_forum_topic.await_args.kwargs["name"] == "House"
    assert bot.send_message.await_count == bot.create_forum_topic.await_count > 0
