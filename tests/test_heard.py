from types import SimpleNamespace
from unittest.mock import AsyncMock

from ghost import outbox
from ghost.bot import delivery, heard

NOTE = {"chat_id": 5, "message_id": 9, "text": "Make <it> private."}


def _bot():
    return SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=20)),
        delete_message=AsyncMock(),
    )


async def test_the_answer_takes_in_the_transcript(paths, settings_for):
    heard.keep(paths, "r1", [{"heard": NOTE}, {"text": "typed"}])
    outbox.put(paths, "Which repository?", run="r1")
    bot = _bot()
    await delivery.deliver_outbox(bot, settings_for(paths), paths)
    bot.send_message.assert_awaited_once()
    said = str(bot.send_message.await_args)
    quote = "Make &lt;it&gt; private.</blockquote>"
    assert said.index(quote) < said.index("Which repository?")
    bot.delete_message.assert_awaited_once_with(5, 9)
    assert heard.of(paths, "r1") == []


async def test_a_transcript_too_long_to_quote_stays(paths, settings_for):
    heard.keep(paths, "r1", [{"heard": {**NOTE, "text": "x" * 3600}}])
    outbox.put(paths, "Done.", run="r1")
    bot = _bot()
    await delivery.deliver_outbox(bot, settings_for(paths), paths)
    assert "xxx" not in str(bot.send_message.await_args)
    bot.delete_message.assert_not_awaited()
