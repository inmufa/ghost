"""Requests no page of ours would send: each is refused, none breaks the server."""

import json

import pytest

from ghost import filelock
from ghost.app.access import cookies, devices
from ghost.app.errors import INVALID, SIGNED_OUT
from tests.app.conftest import LOGIN, code_of

JSON = {"Content-Type": "application/json"}
HALF_A_LETTER = "\ud800"


@pytest.mark.parametrize("field", ["login", "password", "init_data"])
async def test_a_broken_letter_at_the_door_is_refused(page, field):
    body = {"login": LOGIN, "password": "x" * 14, field: HALF_A_LETTER}
    response = await page.ask(
        "POST", "/api/door/keys", data=json.dumps(body), headers=JSON
    )
    assert response.status == 400
    assert await code_of(response) == INVALID


async def test_a_bottomless_body_is_refused(page):
    response = await page.ask(
        "POST", "/api/door/keys", data="[" * 100_000, headers=JSON
    )
    assert response.status == 400
    assert await code_of(response) == INVALID


async def test_a_broken_letter_starts_no_task(inside):
    response = await inside.ask(
        "POST",
        "/api/tasks",
        data=json.dumps({"text": f"Hello {HALF_A_LETTER}"}),
        headers=JSON,
    )
    assert response.status == 400
    state = await (await inside.get("/api/state")).json()
    assert [task["id"] for task in state["tasks"]] == ["ghost"]


@pytest.mark.parametrize("name", [cookies.SESSION, cookies.KNOCK])
async def test_a_cookie_with_broken_letters_lets_nobody_in(page, name):
    page.cookies[name] = "a\udcffb"
    state = await page.get("/api/state")
    assert await code_of(state) == SIGNED_OUT
    entered = await page.post("/api/door/enter")
    assert await entered.json() == {"state": "refused"}


async def test_a_stranger_at_the_door_writes_nothing(page, paths, monkeypatch):
    def never(_file):
        pytest.fail("a stranger made the server lock its file")

    devices.sign_in(paths, "Safari on Mac")
    monkeypatch.setattr(filelock, "held", never)
    page.cookies[cookies.KNOCK] = "made-up"
    entered = await page.post("/api/door/enter")
    assert await entered.json() == {"state": "refused"}
