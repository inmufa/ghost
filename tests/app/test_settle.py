import json

import pytest

from ghost import (
    accounts,
    files,
    followups,
    gitinfo,
    offers,
    pending,
    plans,
    questions,
    runner,
    saved,
    suggestions,
    talk,
)
from ghost.app.access import cookies, devices
from ghost.app.errors import GONE, INVALID
from ghost.app.view import needs

from .conftest import Page, code_of

CHAT = "-100777_1"


@pytest.fixture(autouse=True)
def started(monkeypatch):
    runs = []
    monkeypatch.setattr(runner, "spawn_worker", runs.append)
    return runs


@pytest.fixture
def trip(paths):
    return saved.create(paths, "trip", title="Trip plan")


@pytest.fixture
def waiting(context):
    """The one thing of this kind that waits."""

    def find(kind):
        paths = context.paths
        found = needs.quick(paths, context.settings.projects_file)
        return next(
            one for one in [*found, *needs.pushes_waiting(paths)] if one["kind"] == kind
        )

    return find


@pytest.fixture
def settle(inside):
    async def post(need, *, is_yes, **extra):
        body = {"id": need["id"], "is_yes": is_yes, **extra}
        return await inside.post("/api/needs/settle", body)

    return post


@pytest.fixture
def branch(paths, trip, monkeypatch):
    """Commits of the task that only wait for a yes."""
    found = {"repo": "/nowhere", "branch": "feat/a", "head": "abc"}
    files.write_json(paths.pushes / "trip.json", [found])
    monkeypatch.setattr(gitinfo, "head", lambda _repo: "abc")


def draft(paths, text="We start on Monday."):
    (paths.pending / f"{CHAT}.txt").write_text(text)


def payloads(started):
    return [json.loads(file.read_text()) for file in started]


async def test_a_draft_goes_out_as_shown(paths, waiting, settle):
    draft(paths)
    need = waiting("draft")
    assert (await settle(need, is_yes=True, text=need["text"])).status == 204
    sent = list(paths.approved.glob("*"))
    assert [file.read_text() for file in sent if file.suffix == ".txt"] == [
        "We start on Monday."
    ]
    assert pending.drafts(paths) == []


async def test_an_edited_draft_goes_out_with_the_edit(paths, waiting, settle):
    draft(paths)
    need = waiting("draft")
    assert (await settle(need, is_yes=True, text="We start on Tuesday.")).status == 204
    sent = [file.read_text() for file in paths.approved.glob("*.txt")]
    assert sent == ["We start on Tuesday."]


@pytest.mark.parametrize("text", ["", "  \n "])
async def test_an_emptied_draft_is_not_sent_in_its_old_words(
    paths, waiting, settle, text
):
    draft(paths)
    response = await settle(waiting("draft"), is_yes=True, text=text)
    assert await code_of(response) == 1001
    assert list(paths.approved.glob("*")) == []
    assert pending.drafts(paths)[0].text == "We start on Monday."


async def test_a_draft_that_changed_since_is_not_sent(paths, waiting, settle):
    draft(paths)
    need = waiting("draft")
    draft(paths, "We never start.")
    for text in ("", "We start on Tuesday."):
        response = await settle(need, is_yes=True, text=text)
        assert (response.status, await code_of(response)) == (409, 3000)
    assert list(paths.approved.glob("*")) == []
    assert pending.drafts(paths)[0].text == "We never start."


async def test_a_dropped_draft_is_gone_and_settles_once(paths, waiting, settle):
    draft(paths)
    need = waiting("draft")
    assert (await settle(need, is_yes=False, text="An edit")).status == 204
    assert list(paths.approved.glob("*")) == []
    assert await code_of(await settle(need, is_yes=True)) == 3000


async def test_a_draft_needs_a_signed_in_device(paths, page, waiting):
    draft(paths)
    body = {"id": waiting("draft")["id"], "is_yes": True}
    assert (await page.post("/api/needs/settle", body)).status == 401
    assert pending.drafts(paths)


async def test_an_answer_in_own_words(paths, trip, waiting, settle, started):
    body = {"project": "trip", "question": "Which flat?", "options": ["A", "B"]}
    files.write_json(paths.questions / "trip-flat.json", body)
    need = waiting("question")
    assert await code_of(await settle(need, is_yes=True)) == 1001
    assert (await settle(need, is_yes=True, text="The one by the sea")).status == 204
    assert "The one by the sea" in payloads(started)[0]["text"]
    assert questions.waiting(paths) == []
    assert [row["text"] for row in talk.last(paths, "trip", 2)] == [
        "Which flat?",
        "The one by the sea",
    ]


@pytest.mark.parametrize("is_yes", [True, False])
async def test_a_suggestion(paths, trip, waiting, settle, started, is_yes):
    suggestions.put(paths, "trip", {"source": "bot", "text": "Compare prices"})
    need = waiting("suggestion")
    assert (await settle(need, is_yes=is_yes)).status == 204
    assert [one["text"] for one in payloads(started)] == ["Compare prices"] * is_yes
    assert await code_of(await settle(need, is_yes=is_yes)) == 3000


@pytest.mark.parametrize("is_yes", [True, False])
async def test_a_refused_step(paths, trip, waiting, settle, started, is_yes):
    steps = [{"tool": "Bash", "text": "make clean", "command": "make clean"}]
    offers.put(paths.refused, "trip", {"steps": steps})
    need = waiting("allow")
    assert (await settle(need, is_yes=is_yes)).status == 204
    assert len(started) == int(is_yes)
    assert offers.waiting(paths.refused) == []


async def test_a_step_replaced_by_another_is_not_allowed(
    paths, trip, waiting, settle, started
):
    for command in ("make clean", "make everything"):
        steps = [{"tool": "Bash", "text": command, "command": command}]
        offers.put(paths.refused, "trip", {"steps": steps})
        if command == "make clean":
            need = waiting("allow")
    assert await code_of(await settle(need, is_yes=True)) == 3000
    assert started == []


@pytest.mark.parametrize("is_yes", [True, False])
async def test_a_push_waits_no_more(inside, branch, waiting, settle, started, is_yes):
    need = waiting("push")
    before = await (await inside.get("/api/state")).json()
    assert [one["id"] for one in before["needs"]] == [need["id"]]
    assert (await settle(need, is_yes=is_yes)).status == 204
    assert [run["allow_push"] for run in payloads(started)] == [True] * is_yes
    after = await (await inside.get("/api/state")).json()
    assert after["needs"] == []


@pytest.mark.parametrize("is_yes", [True, False])
async def test_a_new_device_is_let_in_from_a_signed_in_one(
    inside, client, waiting, settle, is_yes
):
    other = Page(client)
    response = await other.keys()
    assert (await response.json())["state"] == "waiting"
    assert (await settle(waiting("device"), is_yes=is_yes)).status == 204
    await other.post("/api/door/enter")
    assert (await other.get("/api/state")).status == (200 if is_yes else 401)


@pytest.mark.parametrize(
    "body",
    [{}, {"id": "draft:a:b"}, {"id": "draft:a:b", "is_yes": "false"}, {"id": 1}],
)
async def test_an_unclear_answer_is_refused(inside, body):
    assert (await inside.post("/api/needs/settle", body)).status == 400


async def test_sign_out_one_then_all(inside, client, paths):
    other = Page(client)
    other.cookies[cookies.SESSION] = devices.sign_in(paths, "Chrome on Linux")
    state = await (await inside.get("/api/state")).json()
    mine = state["thisDevice"]
    other_id = next(one["id"] for one in state["devices"] if one["id"] != mine)
    gone = await inside.post("/api/devices/sign-out", {"id": other_id})
    assert gone.status == 204
    assert (await other.get("/api/state")).status == 401
    assert (await inside.post("/api/devices/sign-out", {"id": "x"})).status == 404
    assert (await inside.post("/api/devices/sign-out")).status == 400
    assert (await inside.post("/api/devices/sign-out-all")).status == 204
    assert inside.cookies[cookies.SESSION] == ""
    assert devices.signed_in(paths) == []


@pytest.fixture
def plan(paths, trip):
    items = [{"from": "Sam", "text": "Move the start to Monday"}]
    plans.save(paths, "7", "trip", "Change the date.", items)


async def test_a_plan_starts_with_a_yes(waiting, settle, plan, started, paths):
    need = waiting("plan")
    assert "Move the start" in need["details"]
    assert (await settle(need, is_yes=True)).status == 204
    assert len(started) == 1
    assert plans.waiting(paths) == []
    assert await code_of(await settle(need, is_yes=True)) == GONE


async def test_a_skipped_plan_runs_nothing(waiting, settle, plan, started, paths):
    assert (await settle(waiting("plan"), is_yes=False)).status == 204
    assert started == []
    assert plans.waiting(paths) == []


async def test_a_plan_talked_over_stays(waiting, settle, plan, started, paths):
    assert (await settle(waiting("plan"), is_yes=True, text="discuss")).status == 204
    assert len(started) == 1
    assert [one.key for one in plans.waiting(paths)] == ["7"]


@pytest.mark.parametrize(("is_yes", "runs"), [(True, 1), (False, 0)])
async def test_a_follow_up_goes_on_or_is_dropped(
    waiting, settle, started, paths, is_yes, runs
):
    watch = {"key": "5", "project": "trip", "ask": "the date"}
    followups.park(paths, watch, [{"from": "Sam", "text": "!3 is wrong"}])
    assert (await settle(waiting("followup"), is_yes=is_yes)).status == 204
    assert len(started) == runs
    assert followups.waiting(paths) == []


@pytest.fixture
def stopped(context, paths, trip, tmp_path):
    context.settings.ACCOUNTS = {"one": tmp_path / "one", "two": tmp_path / "two"}
    files.write_json(paths.runs_done / "9.json", {"project": "trip", "text": "go"})
    hit = {"key": "9", "project": "trip", "text": "resets 9pm", "kind": "owner"}
    files.write_json(paths.limited / "9.json", hit)


@pytest.fixture
def stop_need(context, paths):
    def find():
        settings = context.settings
        found = needs.quick(paths, settings.projects_file, settings.ACCOUNTS)
        return next(one for one in found if one["kind"] == "limit")

    return find


async def test_a_stopped_run_goes_on_with_another_account(
    stop_need, stopped, settle, started, paths, context
):
    need = stop_need()
    assert need["options"] == ["two"]
    refused = await settle(need, is_yes=True, text="three")
    assert await code_of(refused) == INVALID
    assert started == []
    assert (await settle(need, is_yes=True, text="two")).status == 204
    assert accounts.active(paths, context.settings.ACCOUNTS) == "two"
    assert len(started) == 1


async def test_a_stopped_run_can_be_dropped(stop_need, stopped, settle, started, paths):
    assert (await settle(stop_need(), is_yes=False)).status == 204
    assert started == []
    assert not list(paths.limited.glob("*.json"))
