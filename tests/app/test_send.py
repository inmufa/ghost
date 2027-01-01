import json

import pytest

from ghost import control, inbox, runner, saved, slots, talk
from ghost.app.actions import send, uploads
from ghost.asr.client import LowMemoryError

from .conftest import code_of


@pytest.fixture
def started(monkeypatch):
    """Run files of the workers that would have been started."""
    runs = []
    monkeypatch.setattr(runner, "spawn_worker", runs.append)
    return runs


@pytest.fixture
def trip(paths):
    return saved.create(paths, "trip", title="Trip plan")


def said(paths, slot):
    return [(row["from"], row["text"]) for row in talk.last(paths, slot, 10)]


async def test_a_message_starts_the_task_and_is_in_the_talk(
    inside, paths, trip, started
):
    response = await inside.post("/api/tasks/trip/send", {"text": "Book the flat"})
    assert response.status == 204
    payload = json.loads(started[0].read_text())
    assert "Book the flat" in payload["text"]
    assert not payload.get("allow_push")
    assert said(paths, "trip") == [("me", "Book the flat")]


async def test_a_busy_task_gets_it_next(inside, paths, trip, started, monkeypatch):
    monkeypatch.setattr(send, "busy", lambda _paths: True)
    await inside.post("/api/tasks/trip/send", {"text": "And a car"})
    assert started == []
    assert len(control.stacked(slots.scoped(paths, "trip"))) == 1


async def test_a_listening_session_reads_it_at_once(inside, paths, trip, started):
    sp = slots.scoped(paths, "trip")
    inbox.open_live(sp, "run-1", "trip")
    await inside.post("/api/tasks/trip/send", {"text": "Wait"})
    assert started == []
    assert "Wait" in inbox.take(sp)[0]["text"]


async def test_only_the_owners_own_words_allow_a_push(inside, trip, started):
    await inside.post("/api/tasks/trip/send", {"text": "Now push it"})
    assert json.loads(started[0].read_text())["allow_push"]


@pytest.mark.parametrize(
    "body",
    [
        {"text": ""},
        {"text": 5},
        {"text": "x" * 20_001},
        {"text": "a", "files": "b"},
        {"text": "a", "files": [{"id": "../../etc/passwd", "name": "a"}]},
        {"text": "a", "files": [{"id": "app-" + "0" * 32, "name": "a"}]},
        {"text": "a", "files": [{"id": ["app"], "name": "a"}]},
    ],
)
async def test_a_wrong_message_is_refused(inside, paths, trip, started, body):
    response = await inside.post("/api/tasks/trip/send", body)
    assert response.status == 400
    assert started == []
    assert said(paths, "trip") == []


async def test_a_file_goes_with_the_message(inside, context, paths, trip, started):
    response = await inside.ask(
        "POST", "/api/files", params={"name": "../my\nplan.PDF"}, data=b"%PDF"
    )
    file = await response.json()
    assert file["name"] == "../my plan.PDF"
    target = context.uploads / file["id"]
    assert target.suffix == ".pdf"
    assert target.read_bytes() == b"%PDF"
    assert target.stat().st_mode & 0o777 == 0o600
    sent = await inside.post("/api/tasks/trip/send", {"text": "", "files": [file]})
    assert sent.status == 204
    assert str(target) in json.loads(started[0].read_text())["text"]
    assert talk.last(paths, "trip", 1)[0]["files"] == ["../my plan.PDF"]


async def test_a_big_file_is_refused_and_leaves_nothing(inside, context, monkeypatch):
    monkeypatch.setattr(uploads, "MAX_FILE", 10)

    async def pieces():
        for _ in range(3):
            yield b"12345"

    for body in (b"x" * 11, pieces()):
        response = await inside.ask("POST", "/api/files", data=body)
        assert await code_of(response) == 1004
    assert list(context.uploads.glob("app-*")) == []


async def test_uploads_need_a_signed_in_device(page, context):
    response = await page.ask("POST", "/api/files", data=b"a")
    assert response.status == 401
    assert list(context.uploads.glob("app-*")) == []


async def test_a_voice_message_is_sent_as_words(
    inside, paths, trip, started, monkeypatch
):
    async def heard(_settings, path, _language):
        return "book it" if path.read_bytes() == b"sound" else ""

    monkeypatch.setattr(send, "transcribe", heard)
    path = "/api/tasks/trip/voice"
    assert (await inside.ask("POST", path, data=b"sound")).status == 204
    assert said(paths, "trip") == [("me", "book it")]
    assert "book it" in json.loads(started[0].read_text())["text"]
    assert await code_of(await inside.ask("POST", path, data=b"noise")) == 3002


async def test_voice_without_memory_says_so(inside, trip, monkeypatch):
    async def no_room(*_args):
        raise LowMemoryError

    monkeypatch.setattr(send, "transcribe", no_room)
    response = await inside.ask("POST", "/api/tasks/trip/voice", data=b"a")
    assert (response.status, await code_of(response)) == (503, 3003)


async def test_stop_clears_what_waited_in_that_task_only(
    inside, paths, trip, started, monkeypatch
):
    monkeypatch.setattr(send, "busy", lambda _paths: True)
    for task in ("trip", "ghost"):
        await inside.post(f"/api/tasks/{task}/send", {"text": "Go"})
    stopped = []
    monkeypatch.setattr(control, "stop", lambda sp: stopped.append(sp.slot))
    assert (await inside.post("/api/tasks/ghost/stop")).status == 204
    assert stopped == ["general"]
