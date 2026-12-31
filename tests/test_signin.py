from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import Message

from ghost import signin, web
from ghost.bot.callbacks import PadCb
from ghost.bot.handlers import signin as handler
from ghost.locales import t

SETTINGS = SimpleNamespace(WEB_PROFILE="profile", SIGN_IN_EMAIL="a@b.c")


def tap(pad, keys):
    for key in keys:
        pad.press(key)


def test_a_whole_code_is_handed_over_once():
    pad = signin.Pad()
    tap(pad, ["1", "9", "back", "2", "3", "4", "5"])
    assert pad.wait() == "1234"


def test_cancel_and_silence_give_no_code(monkeypatch):
    pad = signin.Pad()
    tap(pad, ["1", "cancel", "2"])
    assert pad.wait() == ""
    monkeypatch.setattr(signin, "CODE_WAIT_SECONDS", 0.01)
    assert signin.Pad().wait() == ""


@pytest.fixture
def site(monkeypatch):
    """A page whose cookies say signed in after the right code."""
    page = MagicMock()
    page.context.cookies.return_value = []

    def typed(code):
        if code == "1234":
            page.context.cookies.return_value = [
                {"name": "hhrole", "value": "applicant"}
            ]

    page.keyboard.type.side_effect = typed

    @contextmanager
    def opened(profile):
        yield page

    monkeypatch.setattr(web, "opened", opened)
    return page


@pytest.mark.parametrize(
    ("code", "outcome"), [("1234", "done"), ("9999", "wrong"), ("", "cancelled")]
)
def test_the_code_decides_the_outcome(site, code, outcome):
    assert signin.hh("profile", "a@b.c", lambda: code) == outcome


def test_an_unexpected_page_asks_for_no_code(site):
    site.wait_for_selector.side_effect = signin.BrowserError("no such step")
    code = MagicMock()
    assert signin.hh("profile", "a@b.c", code) == "changed"
    code.assert_not_called()


def test_no_new_code_when_signed_in(site):
    site.context.cookies.return_value = [{"name": "hhrole", "value": "applicant"}]
    assert signin.hh("profile", "a@b.c", MagicMock()) == "already"
    site.click.assert_not_called()


def pad_message(message_id):
    shown = MagicMock(spec=Message)
    shown.message_id = message_id
    shown.edit_text = AsyncMock()
    shown.edit_reply_markup = AsyncMock()
    return shown


def message(shown=None):
    return SimpleNamespace(answer=AsyncMock(return_value=shown))


async def press(shown, key):
    query = SimpleNamespace(message=shown, answer=AsyncMock())
    await handler.press(query, PadCb(key=key))
    return query


async def test_tapped_digits_sign_in(site):
    shown = pad_message(7)

    async def edited(text, reply_markup=None):
        if text == handler.pad_text(signin.Pad()):
            for digit in "1234":
                await press(shown, digit)

    shown.edit_text.side_effect = edited
    await handler.log_in(message(shown), SimpleNamespace(args="hh"), SETTINGS)
    texts = [call.args[0] for call in shown.edit_text.await_args_list]
    assert texts[-1] == t("login.done")
    assert not any("1234" in text for text in texts)
    assert not handler.pads


async def test_a_busy_browser_is_explained(monkeypatch):
    monkeypatch.setattr(signin, "hh", MagicMock(side_effect=web.WebError("busy")))
    shown = pad_message(7)
    await handler.log_in(message(shown), SimpleNamespace(args="hh"), SETTINGS)
    shown.edit_text.assert_awaited_once_with(t("login.busy"))


async def test_an_old_pad_does_nothing():
    shown = pad_message(99)
    query = await press(shown, "1")
    query.answer.assert_awaited_once_with(t("login.old"))


async def test_only_known_sites():
    asked = message()
    await handler.log_in(asked, SimpleNamespace(args=None), SETTINGS)
    asked.answer.assert_awaited_once_with(t("login.usage"))
