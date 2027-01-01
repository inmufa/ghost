import json

import pytest

from ghost import chat, control, models, runner, saved, slots, talk
from ghost.app.actions import tasks

from .conftest import code_of


@pytest.fixture(autouse=True)
def started(monkeypatch):
    runs = []
    monkeypatch.setattr(runner, "spawn_worker", runs.append)
    return runs


@pytest.fixture
def trip(paths):
    return saved.create(paths, "trip", title="Trip plan")


async def start(inside, text, **extra):
    response = await inside.post("/api/tasks", {"text": text, **extra})
    return (await response.json())["id"]


async def test_a_new_task_is_named_after_its_first_words(inside, paths, started):
    text = "find a quiet flat near the old town for two weeks\nnot too far"
    task = await start(inside, text)
    assert saved.get(paths, task).title == "Find a quiet flat near the old town for"
    assert "not too far" in json.loads(started[0].read_text())["text"]
    assert [row["text"] for row in talk.last(paths, task, 5)] == [text]


async def test_names_never_collide(inside, paths, trip):
    saved.create(paths, "old", title="Old")
    saved.update(paths, "old", archived=True)
    assert await start(inside, "trip") == "trip-2"
    assert await start(inside, "old") == "old-2"
    assert await start(inside, "general") == "general-2"
    assert await start(inside, "квартира") == "task"
    assert await start(inside, "билеты") == "task-2"


async def test_a_task_in_a_project_folder(inside, context, tmp_path, paths):
    (tmp_path / "site").mkdir()
    body = {"site": {"repo": str(tmp_path / "site"), "policy": "draft"}}
    context.settings.projects_file.write_text(json.dumps(body))
    context.registry._mtime = 0
    task = await start(inside, "fix the header", folder="site")
    item = saved.get(paths, task)
    assert (item.kind, item.repo) == ("code", str(tmp_path / "site"))


async def test_an_unknown_folder_or_no_text_is_refused(inside, paths):
    for body in ({"text": "a", "folder": "/etc"}, {"text": " "}, {}):
        assert (await inside.post("/api/tasks", body)).status == 400
    assert saved.load(paths) == {}


async def test_rename_and_model(inside, paths, trip):
    assert (await inside.post("/api/tasks/trip/rename", {"name": "Sea"})).status == 204
    assert saved.get(paths, "trip").title == "Sea"
    wrong = await inside.post("/api/tasks/trip/rename", {"name": "a" * 61})
    assert wrong.status == 400
    assert (await inside.post("/api/tasks/ghost/rename", {"name": "a"})).status == 404
    path, name = "/api/tasks/trip/model", next(iter(models.CHOICES))
    assert (await inside.post(path, {"model": name})).status == 204
    assert models.of_task(paths, "trip") == name
    assert (await inside.post(path, {"model": "gpt"})).status == 400
    assert (await inside.post(path, {"model": ["a"]})).status == 400


async def test_start_fresh_empties_the_talk(inside, paths, trip):
    talk.add(paths, "trip", "me", "Old words")
    chat.remember(paths, "trip", tokens=1, ask="Old words", answer="Done")
    control.stack(slots.scoped(paths, "trip"), {"text": "later", "project": "trip"})
    assert (await inside.post("/api/tasks/trip/fresh")).status == 204
    assert talk.last(paths, "trip", 5) == []
    assert chat.entry(paths, "trip").get("history", []) == []
    assert control.stacked(slots.scoped(paths, "trip")) == []


async def test_close_hides_the_task(inside, paths, trip):
    assert (await inside.post("/api/tasks/trip/close")).status == 204
    assert saved.get(paths, "trip").archived
    assert (await inside.post("/api/tasks/trip/close")).status == 404
    assert (await inside.post("/api/tasks/ghost/close")).status == 404


async def test_a_task_that_does_not_stop_is_not_closed(
    inside, paths, trip, monkeypatch
):
    slots.scoped(paths, "trip")
    monkeypatch.setattr(tasks, "STOP_LOOKS", 1)
    monkeypatch.setattr(runner, "is_busy", lambda _paths: True)
    for action in ("close", "fresh"):
        response = await inside.post(f"/api/tasks/trip/{action}")
        assert (response.status, await code_of(response)) == (409, 3001)
    assert not saved.get(paths, "trip").archived
