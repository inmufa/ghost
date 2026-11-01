from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from ghost import runner
from ghost.bot.handlers.files import receive_file
from ghost.bot.handlers.text import command_text
from ghost.bot.middlewares.allowlist import AllowlistMiddleware
from ghost.bot.middlewares.markdown import BoldMiddleware
from ghost.bot.progress import frame
from ghost.bot.stack import with_quote
from ghost.projects import Project


def private(user_id):
    return {
        "event_from_user": SimpleNamespace(id=user_id),
        "event_chat": SimpleNamespace(type="private"),
    }


async def test_allowlist_lets_the_owner_through_and_drops_others():
    calls = []

    async def handler(event, data):
        calls.append(event)
        return "ok"

    middleware = AllowlistMiddleware(frozenset({1}))
    assert await middleware(handler, "e1", private(1)) == "ok"
    assert await middleware(handler, "e2", private(2)) is None
    assert await middleware(handler, "e3", {}) is None
    assert calls == ["e1"]


async def test_allowlisted_user_is_ignored_inside_a_group():
    async def handler(event, data):
        return "ok"

    middleware = AllowlistMiddleware(frozenset({1}))
    in_group = {
        "event_from_user": SimpleNamespace(id=1),
        "event_chat": SimpleNamespace(type="supergroup"),
    }
    assert await middleware(handler, "e", in_group) is None


async def test_text_command_starts_a_worker_and_acknowledges(paths, monkeypatch):
    launched = []
    monkeypatch.setattr(
        runner,
        "launch",
        lambda p, payload, project: (
            launched.append((payload, project)) or Path("1.json")
        ),
    )
    projects = {
        "kigo": Project(
            "kigo", "/r", "p", frozenset(), frozenset(), None, frozenset({"kigo"})
        )
    }
    registry = SimpleNamespace(get=lambda: projects)
    monkeypatch.setattr("ghost.bot.handlers.text.track", lambda *args: None)
    monkeypatch.setattr("ghost.bot.stack.track", lambda *args: None)
    bot = SimpleNamespace(send_message=AsyncMock(return_value=SimpleNamespace()))
    message = SimpleNamespace(
        text="kigo fix issue 3",
        chat=SimpleNamespace(id=5),
        message_id=9,
        date=datetime.fromtimestamp(1_793_030_400, UTC),
        reply=AsyncMock(),
    )
    await command_text(message, bot, paths, registry)
    assert launched == [
        (
            {
                "source": "bot",
                "kind": "owner",
                "text": "[Oct 26 21:00] fix issue 3",
                "reply_to": 9,
            },
            "kigo",
        )
    ]
    sent = bot.send_message.await_args
    assert sent.args == (5, "Got it (<b>kigo</b>).")


def test_progress_frame_has_cycling_dots():
    assert frame("scan", 0) == "scan"
    assert frame("scan", 3) == "scan..."


async def test_bold_middleware_converts_markdown():
    method = SimpleNamespace(text="**Usage** <b>x</b>", caption=None)

    async def make_request(bot, called):
        return called

    result = await BoldMiddleware()(make_request, None, method)
    assert result.text == "<b>Usage</b> <b>x</b>"


async def test_a_file_with_a_caption_is_saved_and_queued(paths, monkeypatch):
    seen = []

    async def fake_submit(message, bot, paths_, project, text):
        seen.append((project, text))

    monkeypatch.setattr("ghost.bot.handlers.files.submit", fake_submit)
    bot = AsyncMock()
    document = SimpleNamespace(file_name="Kigo holati.pdf")
    message = SimpleNamespace(
        document=document,
        photo=None,
        caption="kigo check my tasks",
        message_id=5,
        chat=SimpleNamespace(id=1),
        answer=AsyncMock(),
    )
    registry = SimpleNamespace(get=dict)
    await receive_file(message, bot, paths, registry)
    _, text = seen[0]
    assert text.startswith("kigo check my tasks\n[attached file Kigo holati.pdf")
    assert "1-5-Kigo_holati.pdf" in text
    bot.download.assert_awaited_once()


def test_a_reply_carries_the_quoted_message():
    original = SimpleNamespace(text="deploy failed on api", caption=None)
    reply = SimpleNamespace(quote=None, reply_to_message=original)
    assert "deploy failed on api" in with_quote(reply, "fix it")
    assert with_quote(SimpleNamespace(quote=None, reply_to_message=None), "x") == "x"
