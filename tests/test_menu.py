from types import SimpleNamespace

import pytest

from ghost import menu


@pytest.fixture
def sent(monkeypatch):
    calls = []

    class FakeBot:
        def __init__(self, _token):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def set_chat_menu_button(self, **kwargs):
            calls.append(kwargs)

    monkeypatch.setattr(menu, "Bot", FakeBot)
    return calls


def _settings(url: str):
    token = SimpleNamespace(get_secret_value=lambda: "1:x")
    return SimpleNamespace(BOT_TOKEN=token, APP_URL=url, REPORT_CHAT_ID=5)


def test_the_button_opens_the_app_and_goes_back(sent):
    menu.switch(_settings("https://example.com"), is_app=True)
    menu.switch(_settings(""), is_app=False)
    assert sent[0]["menu_button"].web_app.url == "https://example.com"
    assert sent[1]["menu_button"].type == "default"
    assert [call["chat_id"] for call in sent] == [5, 5]


def test_the_button_needs_the_address(sent):
    with pytest.raises(ValueError, match="APP_URL"):
        menu.switch(_settings(""), is_app=True)
    assert sent == []
