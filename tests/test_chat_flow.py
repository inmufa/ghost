import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import ghost
from ghost import control, followups, runner, slots
from ghost.bot.alerts import cards
from ghost.bot.callbacks import FollowCb
from ghost.bot.handlers import commands, unknown
from ghost.bot.handlers import followups as followup_handlers
from ghost.locales import t


async def test_one_limit_message_for_many_team_runs(paths, settings_for):
    bot = SimpleNamespace(send_message=AsyncMock())
    for key in ("1", "2", "3"):
        hit = {"key": key, "project": None, "text": "weekly", "kind": "team_batch"}
        (paths.limited / f"{key}.json").write_text(json.dumps(hit))
    await cards.announce_limits(bot, settings_for(paths), paths)
    await cards.announce_limits(bot, settings_for(paths), paths)
    assert bot.send_message.await_count == 1


@pytest.mark.parametrize("text", ["/tasks", "hello"])
async def test_any_other_message_gets_the_app_button(settings_for, paths, text):
    settings = settings_for(paths)
    settings.APP_URL = "https://ghost.example"
    message = SimpleNamespace(text=text, answer=AsyncMock())
    await unknown.unknown(message, settings)
    sent = message.answer.await_args
    assert sent.args[0] == t("app.only")
    button = sent.kwargs["reply_markup"].inline_keyboard[0][0]
    assert button.web_app.url.startswith("https://ghost.example")


async def test_start_answers_with_the_app_button(settings_for, paths):
    settings = settings_for(paths)
    settings.APP_URL = "https://ghost.example"
    message = SimpleNamespace(text="/start", answer=AsyncMock())
    await commands.start(message, settings)
    assert message.answer.await_args.kwargs["reply_markup"] is not None


async def test_a_button_of_an_old_message_points_to_the_app():
    query = SimpleNamespace(answer=AsyncMock())
    await unknown.stale_button(query)
    query.answer.assert_awaited_once_with(t("app.only"), show_alert=True)


def test_nothing_makes_a_topic():
    sources = Path(ghost.__file__).parent.rglob("*.py")
    assert not [f.name for f in sources if "create_forum_topic" in f.read_text()]


async def test_continue_starts_the_follow_up_and_says_so(paths, monkeypatch):
    runs = []
    monkeypatch.setattr(runner, "spawn_worker", runs.append)
    monkeypatch.setattr(followup_handlers, "Message", SimpleNamespace)
    monkeypatch.setattr(followups, "take", lambda *_: {"project": "kigo"})
    monkeypatch.setattr(followups, "continue_text", lambda _data: "go on")
    message = SimpleNamespace(
        answer=AsyncMock(), edit_reply_markup=AsyncMock(), chat=SimpleNamespace(id=5)
    )
    query = SimpleNamespace(answer=AsyncMock(), message=message)
    data = FollowCb(action="continue", name="n")
    await followup_handlers.answer(query, data, paths)
    assert len(runs) == 1
    assert control.stacked(slots.scoped(paths, "kigo")) == []
    message.answer.assert_awaited_once_with(t("followup.started"))
