from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from ghost import plans, runner
from ghost.bot import keyboards
from ghost.bot.handlers import plans as plan_handlers

ITEM = {"src": "group", "from": "Anvar", "text": "deploy please"}


def test_plan_and_question_buttons_are_one_per_row():
    plan = keyboards.plan_keyboard("1")
    ask = keyboards.question_keyboard("1", ["a long option", "another long one"])
    assert [len(row) for row in plan.inline_keyboard] == [1, 1, 1]
    assert [len(row) for row in ask.inline_keyboard] == [1, 1]


async def test_chat_about_a_plan_starts_a_talk_and_keeps_the_plan(paths, monkeypatch):
    plans.save(paths, "1793000000000000000", "kigo", "do x", [ITEM])
    launched = []
    monkeypatch.setattr(
        runner,
        "launch",
        lambda p, payload, project: launched.append(payload) or Path("k"),
    )
    monkeypatch.setattr(plan_handlers, "track", lambda *a: None)
    message = SimpleNamespace(reply=AsyncMock())
    monkeypatch.setattr(plan_handlers, "Message", SimpleNamespace)
    query = SimpleNamespace(answer=AsyncMock(), message=message)
    cb = SimpleNamespace(key="1793000000000000000")
    await plan_handlers.discuss_plan(query, cb, None, paths)
    assert launched[0]["kind"] == "owner"
    assert "do x" in launched[0]["text"]
    assert plans.peek(paths, "1793000000000000000")
