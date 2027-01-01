"""Choosing the first password: every way somebody else could try to do it."""

import asyncio
import logging
import stat

import pytest

from ghost.app import errors
from ghost.app.access import cookies, devices, lockout, password

from .conftest import LOGIN, ORIGIN, OWNER, PASSWORD, Page, code_of, sign

NEW = "another made up phrase"


@pytest.fixture
def file(context):
    """No password is set yet."""
    context.settings.APP_FILE.unlink()
    return context.settings.APP_FILE


def choose(page: Page, proof: str | None = None, secret=NEW, login=LOGIN, **extra):
    body = {"login": login, "password": secret, **extra}
    body["init_data"] = sign() if proof is None else proof
    return page.post("/api/door/first", body)


def ask(page: Page, proof: str | None = None):
    body = {"init_data": sign() if proof is None else proof}
    return page.post("/api/door/first", body)


async def test_the_owner_chooses_it_in_telegram_and_is_in(page, file, context, caplog):
    caplog.set_level(logging.DEBUG)
    assert await (await ask(page)).json() == {"is_free": True}
    response = await choose(page, login=f" {LOGIN} ")
    assert await response.json() == {"state": "allowed"}
    assert password.is_right(file, LOGIN, NEW)
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert [one.name for one in file.parent.iterdir()] == [file.name]
    assert (await page.get("/api/nothing")).status == 404
    (alert,) = context.bot.sent
    assert alert["chat_id"] == OWNER
    assert NEW not in str(alert) + caplog.text + file.read_text()


@pytest.mark.parametrize(
    "proof",
    ["nonsense", sign(OWNER + 1), sign(token="42:another-bot"), sign(age=-3600)],
)
async def test_nobody_else_chooses_or_learns_that_it_is_free(page, file, paths, proof):
    for response in (await ask(page, proof), await choose(page, proof)):
        assert await code_of(response) == errors.NOT_YOUR_TELEGRAM
    assert not password.is_set(file)
    assert devices.signed_in(paths) == []
    assert cookies.SESSION not in page.cookies


async def test_a_plain_browser_is_only_sent_to_telegram(page, file, paths):
    paths.bot_name.write_text("some_bot")
    assert await (await ask(page, "")).json() == {"is_free": True, "bot": "some_bot"}
    assert await code_of(await choose(page, "")) == errors.NOT_YOUR_TELEGRAM
    assert not password.is_set(file)
    assert devices.signed_in(paths) == []


async def test_a_plain_browser_learns_nothing_once_it_is_set(page, context, paths):
    paths.bot_name.write_text("some_bot")
    assert await (await ask(page, "")).json() == {"is_free": False}


async def test_a_proof_from_earlier_does_not_count(page, file):
    response = await choose(page, sign(age=3700))
    assert await code_of(response) == errors.OLD_TELEGRAM
    assert not password.is_set(file)


async def test_a_password_that_is_set_stays(page, context, paths):
    mine = devices.sign_in(paths, "Safari on Mac")
    assert await (await ask(page)).json() == {"is_free": False}
    assert await code_of(await choose(page)) == errors.PASSWORD_SET
    assert password.is_right(context.settings.APP_FILE, LOGIN, PASSWORD)
    assert devices.find(paths, mine)
    assert cookies.SESSION not in page.cookies
    assert context.bot.sent == []


@pytest.mark.parametrize("damage", ["empty", "garbage", "closed", "dangling"])
async def test_a_damaged_file_is_not_an_invitation(page, file, tmp_path, damage):
    if damage == "dangling":
        file.symlink_to(tmp_path / "nowhere.json")
    else:
        file.write_text("" if damage == "empty" else "{")
    if damage == "closed":
        file.chmod(0)
    assert await (await ask(page)).json() == {"is_free": False}
    assert await code_of(await choose(page)) == errors.PASSWORD_SET
    assert not (tmp_path / "nowhere.json").exists()


async def test_two_at_once_leave_one_password(client, file, paths):
    words = [f"made up phrase number {number}" for number in range(4)]
    answers = await asyncio.gather(*(choose(Page(client), secret=one) for one in words))
    assert sorted(one.status for one in answers) == [200, 409, 409, 409]
    winner = words[[one.status for one in answers].index(200)]
    assert password.is_right(file, LOGIN, winner)
    assert len(devices.signed_in(paths)) == 1


def test_a_password_written_meanwhile_is_not_replaced(file):
    password.save(file, LOGIN, PASSWORD)
    with pytest.raises(errors.AppError) as refusal:
        password.save_first(file, "someone", NEW)
    assert refusal.value.code == errors.PASSWORD_SET
    assert password.is_right(file, LOGIN, PASSWORD)
    assert [one.name for one in file.parent.iterdir()] == [file.name]


@pytest.mark.parametrize(
    ("login", "secret"),
    [(LOGIN, "x" * 13), (LOGIN, "x" * 257), ("", NEW), ("  ", NEW), ("x" * 65, NEW)],
)
async def test_the_same_rules_as_on_the_computer(page, file, login, secret):
    response = await choose(page, login=login, secret=secret)
    assert await code_of(response) == errors.INVALID
    assert not password.is_set(file)


@pytest.mark.parametrize("origin", ["", "null", "https://evil.example"])
async def test_other_pages_cannot_choose_it(client, file, origin):
    response = await choose(Page(client, origin=origin))
    assert await code_of(response) == errors.FORBIDDEN
    assert not password.is_set(file)


async def test_guessing_proofs_locks_the_address(page, client, file):
    for _ in range(lockout.PER_ADDRESS):
        await choose(page, "nonsense")
    assert await code_of(await choose(page)) == errors.LOCKED
    assert not password.is_set(file)
    elsewhere = Page(client, ORIGIN, "198.51.100.4")
    assert (await choose(elsewhere)).status == 200


async def test_devices_from_before_are_signed_out(page, file, paths):
    old = devices.sign_in(paths, "Safari on Mac")
    assert (await choose(page)).status == 200
    assert devices.find(paths, old) is None
    assert len(devices.signed_in(paths)) == 1
