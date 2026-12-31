import io
import json
import urllib.error
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ghost import venice
from ghost.bot.handlers.venice import ask_venice
from ghost.locales import TEXTS, t


def reply(text):
    return io.BytesIO(
        json.dumps({"choices": [{"message": {"content": text}}]}).encode()
    )


def refuse(code):
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)

    return opener


@pytest.fixture
def api(monkeypatch):
    sent = []

    def opener(request, timeout):
        sent.append(request)
        return reply(f"answer {len(sent)}")

    monkeypatch.setattr(venice.urllib.request, "urlopen", opener)
    return sent


@pytest.fixture
def ask(paths, tmp_path):
    key_file = tmp_path / "venice.key"
    venice.save_key(key_file, "secret")
    settings = SimpleNamespace(VENICE_KEY_FILE=key_file, VENICE_MODEL="m")

    async def send(args):
        message = SimpleNamespace(
            answer=AsyncMock(), chat=SimpleNamespace(id=1), message_thread_id=None
        )
        bot = SimpleNamespace(send_chat_action=AsyncMock(), id=1)
        command = SimpleNamespace(args=args)
        await ask_venice(message, command, bot, settings, paths)
        return [call.args[0] for call in message.answer.await_args_list]

    return SimpleNamespace(send=send, key_file=key_file)


async def test_the_next_question_carries_the_conversation(api, ask):
    assert await ask.send("one") == ["answer 1"]
    assert await ask.send("two") == ["answer 2"]
    body = json.loads(api[1].data)
    assert [m["content"] for m in body["messages"][1:]] == ["one", "answer 1", "two"]
    assert api[1].get_header("Authorization") == "Bearer secret"


async def test_new_forgets_the_conversation(api, ask, paths):
    await ask.send("one")
    assert await ask.send("new") == [t("venice.new")]
    assert venice.history(paths) == []


async def test_only_the_last_messages_are_kept(api, ask, paths):
    for index in range(venice.KEPT_MESSAGES):
        await ask.send(str(index))
    assert len(venice.history(paths)) == venice.KEPT_MESSAGES


@pytest.mark.parametrize(
    ("code", "reason"), [(401, "key"), (402, "credit"), (429, "busy"), (500, "failed")]
)
async def test_a_refusal_is_explained_and_not_kept(
    code, reason, ask, paths, monkeypatch
):
    monkeypatch.setattr(venice.urllib.request, "urlopen", refuse(code))
    assert await ask.send("one") == [TEXTS[f"venice.{reason}"]]
    assert venice.history(paths) == []


async def test_an_empty_answer_is_explained(ask, monkeypatch):
    monkeypatch.setattr(
        venice.urllib.request, "urlopen", lambda request, timeout: reply(None)
    )
    assert await ask.send("one") == [t("venice.empty")]


async def test_without_a_key_nothing_is_sent(api, ask):
    ask.key_file.unlink()
    assert await ask.send("one") == [t("venice.no_key")]
    assert not api


def test_the_key_file_is_private(tmp_path):
    file = tmp_path / "ghost" / "venice.key"
    venice.save_key(file, "secret")
    assert file.stat().st_mode & 0o777 == 0o600
    assert venice.key_of(file) == "secret"


def test_check_accepts_a_key_without_credit(monkeypatch):
    monkeypatch.setattr(venice.urllib.request, "urlopen", refuse(402))
    assert venice.check("k", "m") is False
    monkeypatch.setattr(venice.urllib.request, "urlopen", refuse(401))
    with pytest.raises(venice.VeniceError):
        venice.check("k", "m")
