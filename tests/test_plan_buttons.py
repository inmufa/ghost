from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.types import InlineKeyboardButton

from ghost import plans, runner
from ghost.bot import keyboards
from ghost.bot.handlers import plans as plan_handlers

ITEM = {"src": "group", "from": "Anvar", "text": "deploy please"}


def _widths(labels: list[str]) -> list[int]:
    markup = keyboards.side_by_side(
        [InlineKeyboardButton(text=x, callback_data="x") for x in labels]
    )
    assert [b.text for row in markup.inline_keyboard for b in row] == labels
    return [len(row) for row in markup.inline_keyboard]


@pytest.mark.parametrize(
    ("labels", "widths"),
    [
        (["1", "2", "3"], [3]),
        (list("12345"), [5]),
        (list("123456"), [3, 3]),
        (list("1234567"), [4, 3]),
        ([str(n) for n in range(1, 11)], [5, 5]),
        (["Start", "Skip"], [2]),
        (["Yes", "No", "Later"], [3]),
        (["Accept and run", "Deny", "Chat about it"], [2, 1]),
        (["Merge it into develop now", "Wait"], [1, 1]),
        (["Yes", "No", "Ask the team what they prefer"], [2, 1]),
    ],
)
def test_short_labels_share_a_row(labels: list[str], widths: list[int]) -> None:
    assert _widths(labels) == widths


def test_answers_to_a_yes_or_no_share_a_row() -> None:
    markup = keyboards.followup_keyboard("1")
    assert [len(row) for row in markup.inline_keyboard] == [2]


async def test_chat_about_a_plan_starts_a_talk_and_keeps_the_plan(paths, monkeypatch):
    plans.save(paths, "1793000000000000000", "kigo", "do x", [ITEM])
    launched = []
    monkeypatch.setattr(
        runner,
        "launch",
        lambda p, payload, project: launched.append(payload) or Path("k"),
    )
    query = SimpleNamespace(answer=AsyncMock(), message=None)
    cb = SimpleNamespace(key="1793000000000000000")
    await plan_handlers.discuss_plan(query, cb, paths)
    assert launched[0]["kind"] == "owner"
    assert "do x" in launched[0]["text"]
    assert plans.peek(paths, "1793000000000000000")
