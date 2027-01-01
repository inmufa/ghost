from types import SimpleNamespace

from ghost.bot.middlewares.allowlist import AllowlistMiddleware
from ghost.bot.middlewares.markdown import BoldMiddleware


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


async def test_bold_middleware_converts_markdown():
    method = SimpleNamespace(text="**Usage** <b>x</b>", caption=None)

    async def make_request(bot, called):
        return called

    result = await BoldMiddleware()(make_request, None, method)
    assert result.text == "<b>Usage</b> <b>x</b>"
