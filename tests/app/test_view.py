import asyncio
import json
import os
import subprocess

import pytest

from ghost import control, gitinfo, models, offers, pending, pushes, saved, slots, talk
from ghost.app.access import devices
from ghost.app.view import live, needs, tasks
from ghost.worker import engine, make_job

from .conftest import sign


@pytest.fixture(autouse=True)
def quick_looks(monkeypatch):
    monkeypatch.setattr(live, "LOOK_SECONDS", 0.01)
    monkeypatch.setattr(live, "_limits", lambda _context: [])


@pytest.fixture
def trip(paths, tmp_path):
    (tmp_path / "site").mkdir()
    return saved.create(paths, "trip", title="Trip plan", repo=str(tmp_path / "site"))


async def next_event(response) -> tuple[str, object]:
    async with asyncio.timeout(3):
        while line := (await response.content.readline()).decode():
            if line.startswith("event: "):
                name = line.removeprefix("event: ").strip()
                data = (await response.content.readline()).decode()
                return name, json.loads(data.removeprefix("data: "))
    return "closed", None


async def next_of(response, name: str):
    while True:
        event, data = await next_event(response)
        if event in (name, "closed"):
            return data


async def test_state_lists_the_chat_first_then_the_tasks(inside, paths, trip):
    talk.add(paths, "trip", "ghost", "Booked.\n\nDetails:\nRoom 4")
    state = await (await inside.get("/api/state")).json()
    assert [(one["id"], one["name"]) for one in state["tasks"]] == [
        ("ghost", "Ghost"),
        ("trip", "Trip plan"),
    ]
    last = state["tasks"][1]["last"]
    assert (last["text"], last["details"]) == ("Booked.", "Room 4")
    assert state["tasks"][1]["folder"] == "site"
    assert state["thisDevice"] == state["devices"][0]["id"]


async def test_the_state_names_the_build_of_the_page(inside, context, tmp_path):
    context.settings.APP_PAGES = tmp_path / "dist"
    assert (await (await inside.get("/api/state")).json())["page"] == ""
    context.settings.APP_PAGES.mkdir(exist_ok=True)
    page = context.settings.APP_PAGES / "index.html"
    page.write_text("x")
    os.utime(page, (5, 5))
    assert (await (await inside.get("/api/state")).json())["page"] == "5"


async def test_an_archived_task_is_not_shown(inside, paths, trip):
    saved.update(paths, "trip", archived=True)
    state = await (await inside.get("/api/state")).json()
    assert [one["id"] for one in state["tasks"]] == ["ghost"]
    assert (await inside.get("/api/tasks/trip/talk")).status == 404


@pytest.mark.parametrize("name", ["nobody", "..%2F..%2Fsaved", "general", "trip.team"])
async def test_only_known_tasks_have_a_talk(inside, trip, name):
    assert (await inside.get(f"/api/tasks/{name}/talk")).status == 404


async def test_the_talk_of_a_task(inside, paths, trip):
    talk.add(paths, "trip", "me", "Book it")
    talk.add(paths, "trip", "ghost", "Booked")
    rows = await (await inside.get("/api/tasks/trip/talk")).json()
    assert [(row["from"], row["text"]) for row in rows] == [
        ("me", "Book it"),
        ("ghost", "Booked"),
    ]


@pytest.mark.parametrize("path", ["/api/state", "/api/live", "/api/tasks/ghost/talk"])
async def test_nothing_is_shown_without_a_device(page, path):
    assert (await page.get(path)).status == 401


async def test_another_telegram_account_cannot_use_the_cookie(inside):
    other = {"X-Telegram-Init-Data": sign(user=7)}
    forged = {"X-Telegram-Init-Data": sign(token="42:someone-else")}
    own = {"X-Telegram-Init-Data": sign(age=90_000)}
    assert (await inside.get("/api/state", headers=other)).status == 403
    assert (await inside.get("/api/state", headers=forged)).status == 403
    assert (await inside.get("/api/state", headers=own)).status == 200


async def test_live_sends_the_state_and_then_only_what_changed(inside, paths, trip):
    response = await inside.get("/api/live")
    assert response.headers["X-Accel-Buffering"] == "no"
    name, first = await next_event(response)
    assert (name, len(first["tasks"])) == ("state", 2)
    talk.add(paths, "trip", "ghost", "Booked")
    assert await next_event(response) == (
        "said",
        {"task": "trip", "messages": [talk_row(paths, "trip")]},
    )
    name, card = await next_of_changed(response)
    assert (name, card["id"]) == ("task", "trip")
    saved.update(paths, "trip", archived=True)
    assert await next_of(response, "gone") == "trip"
    response.close()


def talk_row(paths, slot):
    row = talk.last(paths, slot, 1)[0]
    return {
        "id": row["id"],
        "from": row["from"],
        "text": row["text"],
        "at": int(row["at"] * 1000),
    }


async def next_of_changed(response):
    while True:
        name, data = await next_event(response)
        if name not in ("limits", "devices"):
            return name, data


async def test_live_ends_when_the_device_is_signed_out(inside, paths):
    response = await inside.get("/api/live")
    await next_event(response)
    devices.sign_out(paths)
    assert await next_of(response, "out") == ""
    assert await next_event(response) == ("closed", None)


async def test_nobody_listening_means_nobody_looks(inside, client):
    response = await inside.get("/api/live")
    await next_event(response)
    hub = client.app[live.HUB]
    assert len(hub.listeners) == 1
    hub.leave(next(iter(hub.listeners)))
    await asyncio.wait_for(hub._loop, 2)
    response.close()


def test_a_page_that_does_not_read_is_let_go(monkeypatch):
    monkeypatch.setattr(live, "MAX_WAITING", 2)
    listener = live.Listener("one")
    for _ in range(5):
        listener.put(("task", {}))
    found = [listener.events.get_nowait() for _ in range(listener.events.qsize())]
    assert found == [("task", {}), ("task", {}), live.LATE]


def shown(paths, projects_file):
    return needs.newest_first(
        [*needs.quick(paths, projects_file), *needs.pushes_waiting(paths)]
    )


def test_what_waits_for_the_owner(paths, tmp_path, trip):
    projects = tmp_path / "projects.json"
    projects.write_text('{"site": {"repo": "/r", "groups": {"-100": "Site team"}}}')
    question = {"project": "trip", "question": "Which day?", "options": ["Mon", "Tue"]}
    (paths.questions / "trip-day.json").write_text(json.dumps(question))
    offers.put(paths.refused, "trip", {"steps": [{"text": "rm -r old"}]})
    offers.put(paths.suggested, "trip", {"text": "Add a map\nwith pins"})
    (paths.pending / "to_-100_5.txt").write_text("Done today")
    devices.knock(paths, "Chrome on Windows")
    found = {need["kind"]: need for need in shown(paths, projects)}
    assert found["question"]["options"] == ["Mon", "Tue"]
    assert found["allow"]["details"] == "rm -r old"
    assert found["suggestion"]["title"] == "Add a map"
    assert found["draft"]["to"] == "Site team"
    assert found["draft"]["task"] == "site"
    assert found["device"]["code"].isdigit()


def test_a_changed_draft_is_a_new_need(paths, tmp_path):
    draft = paths.pending / "ticket-1.txt"
    draft.write_text("first")
    need = shown(paths, tmp_path / "none")[0]
    assert needs.find(paths, tmp_path / "none", need["id"]) == need
    draft.write_text("second")
    assert pending.drafts(paths)[0].text == "second"
    assert needs.find(paths, tmp_path / "none", need["id"]) is None


def test_a_push_lists_its_changes(paths, tmp_path, trip):
    repo = tmp_path / "site"
    commands = (
        ["init", "-q"],
        [
            "-c",
            "user.name=a",
            "-c",
            "user.email=a@b.c",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "map",
        ],
        ["remote", "add", "origin", "git@github.com:a/b.git"],
    )
    for command in commands:
        subprocess.run(["git", "-C", str(repo), *command], check=True)
    waiting = [{"repo": str(repo), "branch": "main", "head": gitinfo.head(str(repo))}]
    (paths.pushes / "trip.json").write_text(json.dumps(waiting))
    assert pushes.waiting(paths, "trip") == waiting
    need = needs.pushes_waiting(paths)[0]
    assert need["title"] == "Push 1 change to GitHub"
    assert need["changes"] == ["map"]


def test_a_waiting_run_counts_as_work(paths, trip):
    control.stack(slots.scoped(paths, "trip"), {"text": "go"})
    card = tasks.cards(paths, {}, lambda _slot: None)[1]
    assert (card["isWorking"], card["step"]) == (True, tasks.STARTING)
    control.pause(paths)
    assert tasks.cards(paths, {}, lambda _slot: None)[1]["step"] == tasks.PAUSED


def test_a_task_called_ghost_is_not_the_chat():
    assert tasks.slot_of(tasks.id_of("ghost")) == "ghost"
    assert tasks.slot_of("ghost") == saved.GENERAL


@pytest.mark.parametrize("slot", ["trip", ""])
def test_the_model_of_a_task_wins(paths, settings_for, trip, slot, monkeypatch):
    monkeypatch.setattr("ghost.accounts.active_usage", lambda *_: {})
    models.choose(paths, "sonnet")
    models.choose_for(paths, slot or saved.GENERAL, "haiku")
    run = paths.runs / "1.json"
    run.write_text(json.dumps({"text": "go", "project": slot}))
    assert engine(make_job(settings_for(paths), paths, run))[0] == "haiku"
    card = tasks.cards(paths, {}, lambda _slot: None)[1 if slot else 0]
    assert card["model"] == "haiku"
