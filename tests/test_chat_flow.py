import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ghost import outbox
from ghost.bot import delivery, progress
from ghost.bot.handlers import commands, files, unknown
from ghost.locales import t


def _bot(**extra):
    sent = SimpleNamespace(message_id=9, chat=SimpleNamespace(id=5))
    return SimpleNamespace(
        send_message=AsyncMock(return_value=sent),
        delete_message=AsyncMock(),
        edit_message_text=AsyncMock(),
        **extra,
    )


async def test_the_answer_replaces_the_progress_message(paths, settings_for):
    bot = _bot()
    (paths.activity / "77.msg").write_text('{"chat_id": 5, "message_id": 3}')
    outbox.put(paths, "Done.", run="77")
    await delivery.deliver_outbox(bot, settings_for(paths), paths)
    bot.delete_message.assert_awaited_once_with(5, 3)
    assert bot.send_message.await_count == 1
    assert list(paths.outbox.iterdir()) == []


async def test_a_failed_delivery_does_not_repeat_sent_parts(paths, settings_for):
    bot = _bot()
    ok = bot.send_message.return_value
    bot.send_message.side_effect = [ok, OSError("network")]
    outbox.put(paths, "Start.\n\n" + "word " * 1000)
    with pytest.raises(OSError, match="network"):
        await delivery.deliver_outbox(bot, settings_for(paths), paths)
    bot.send_message.side_effect = None
    await delivery.deliver_outbox(bot, settings_for(paths), paths)
    texts = [call.args[1] for call in bot.send_message.await_args_list]
    assert sum("Start." in text for text in texts) == 1


async def test_one_limit_message_for_many_team_runs(paths, settings_for):
    bot = _bot()
    for key in ("1", "2", "3"):
        hit = {"key": key, "project": None, "text": "weekly", "kind": "team_batch"}
        (paths.limited / f"{key}.json").write_text(json.dumps(hit))
    await delivery.announce_limits(bot, settings_for(paths), paths)
    await delivery.announce_limits(bot, settings_for(paths), paths)
    assert bot.send_message.await_count == 1


async def test_progress_is_followed_again_after_a_restart(paths):
    bot = _bot()
    note = {"chat_id": 5, "message_id": 3, "slot": "general"}
    (paths.activity / "88.msg").write_text(json.dumps(note))
    progress.resume(bot, paths)
    await asyncio.gather(*progress._running.values())
    bot.delete_message.assert_awaited_once_with(5, 3)


async def test_an_album_becomes_one_message(paths, monkeypatch):
    monkeypatch.setattr(files, "ALBUM_SECONDS", 0.01)
    submit = AsyncMock()
    monkeypatch.setattr(files, "submit", submit)
    monkeypatch.setattr(files, "address", lambda _p, _m, text, _r: (None, text))
    bot = SimpleNamespace(download=AsyncMock())
    album = [
        SimpleNamespace(
            message_id=number,
            media_group_id="g",
            document=None,
            photo=["small", "big"],
            caption="look" if number == 2 else None,
            chat=SimpleNamespace(id=5),
        )
        for number in (1, 2, 3)
    ]
    registry = SimpleNamespace(get=dict)
    await asyncio.gather(
        *(files.receive_file(one, bot, paths, registry) for one in album)
    )
    assert submit.await_count == 1
    text = submit.await_args.args[-1]
    assert text.startswith("look")
    assert text.count("photo.jpg, saved at") == 3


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
