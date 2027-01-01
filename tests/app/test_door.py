import asyncio
import stat

import pytest

from ghost.app import errors
from ghost.app.access import cookies, devices, lockout, password
from ghost.bot.callbacks import KnockCb

from .conftest import OWNER, PASSWORD, Page, code_of, sign


async def test_telegram_needs_password_and_its_own_proof(page, paths):
    response = await page.keys(init_data=sign())
    assert await response.json() == {"state": "allowed"}
    assert [one.name for one in devices.signed_in(paths)] == ["Telegram on a computer"]
    assert (await page.keys("wrong words for sure", init_data=sign())).status == 401


@pytest.mark.parametrize(
    "proof",
    [
        sign(OWNER + 1),
        sign(token="42:another-bot"),
        sign() + "&user=%7B%22id%22%3A1%7D",
        sign().replace("first_name", "last_name"),
        sign(age=-3600),
        "hash=1",
        "nonsense",
        sign("1120883710"),
    ],
)
async def test_forged_or_foreign_telegram_is_refused(page, paths, proof):
    response = await page.keys(init_data=proof)
    assert await code_of(response) == errors.NOT_YOUR_TELEGRAM
    assert devices.signed_in(paths) == []
    assert cookies.SESSION not in page.cookies


async def test_old_telegram_proof_cannot_sign_in(page):
    response = await page.keys(init_data=sign(age=3700))
    assert await code_of(response) == errors.OLD_TELEGRAM


async def test_session_cookie_is_strict_and_only_its_hash_is_stored(page, paths):
    response = await page.keys(init_data=sign())
    line = response.headers["Set-Cookie"]
    for part in ("HttpOnly", "Secure", "SameSite=Strict", "Path=/", "Max-Age=2592000"):
        assert part in line
    stored = paths.root / "app" / "devices.json"
    assert page.cookies[cookies.SESSION] not in stored.read_text()
    assert stat.S_IMODE(stored.stat().st_mode) == 0o600


async def test_framed_telegram_cookie_stays_in_its_frame(page):
    response = await page.keys(init_data=sign(), is_framed=True)
    assert "SameSite=None; Partitioned" in response.headers["Set-Cookie"]
    response = await page.keys(is_framed=True)
    assert "SameSite=Strict" in response.headers["Set-Cookie"]


async def test_first_browser_waits_for_the_tap_in_telegram(page, context, paths):
    body = await (await page.keys()).json()
    assert body["state"] == "waiting"
    alert = context.bot.sent[0]
    assert alert["chat_id"] == OWNER
    assert body["code"] in alert["text"]
    allow, _ = alert["reply_markup"].inline_keyboard[0]
    assert (await (await page.post("/api/door/enter")).json())["state"] == "waiting"
    assert cookies.SESSION not in page.cookies
    knock = KnockCb.unpack(allow.callback_data)
    assert devices.settle(paths, knock.key, is_allowed=True)
    assert (await (await page.post("/api/door/enter")).json())["state"] == "allowed"
    assert devices.find(paths, page.cookies[cookies.SESSION])
    assert not devices.settle(paths, knock.key, is_allowed=True)


async def test_an_allowed_knock_signs_in_once(page, paths):
    await page.keys()
    knock_cookie = page.cookies[cookies.KNOCK]
    devices.settle(paths, devices.waiting(paths)[0].id, is_allowed=True)
    await page.post("/api/door/enter")
    page.cookies[cookies.KNOCK] = knock_cookie
    assert (await (await page.post("/api/door/enter")).json())["state"] == "refused"
    assert len(devices.signed_in(paths)) == 1


async def test_next_browser_gets_no_allow_button_in_telegram(inside, client, context):
    await Page(client).keys()
    buttons = context.bot.sent[0]["reply_markup"].inline_keyboard[0]
    assert [one.callback_data for one in buttons] == [None]
    assert buttons[0].web_app.url == context.settings.APP_URL + "/"


async def test_refused_and_late_knocks_stay_out(page, paths, monkeypatch):
    await page.keys()
    devices.settle(paths, devices.waiting(paths)[0].id, is_allowed=False)
    assert (await (await page.post("/api/door/enter")).json())["state"] == "refused"
    await page.keys()
    late = devices.waiting(paths)[0].at + devices.KNOCK_SECONDS + 1
    monkeypatch.setattr(devices.time, "time", lambda: late)
    assert (await (await page.post("/api/door/enter")).json())["state"] == "refused"


async def test_five_wrong_tries_lock_the_address_and_tell_the_owner(client, context):
    page = Page(client)
    for _ in range(lockout.PER_ADDRESS):
        assert await code_of(await page.keys("wrong words for sure")) == 2001
    response = await page.keys()
    assert await code_of(response) == errors.LOCKED
    assert int(response.headers["Retry-After"]) > 800
    assert len(context.bot.sent) == 1
    assert page.address in context.bot.sent[0]["text"]
    assert (await Page(client, address="198.51.100.2").keys()).status == 200


async def test_parallel_tries_cannot_pass_the_limit(page):
    tries = [page.keys("wrong words for sure") for _ in range(12)]
    codes = [await code_of(one) for one in await asyncio.gather(*tries)]
    assert codes.count(errors.WRONG_KEYS) == lockout.PER_ADDRESS


async def test_many_addresses_lock_everyone_but_the_owners_telegram(client):
    for number in range(lockout.OVERALL):
        other = Page(client, address=f"198.51.100.{number}")
        await other.keys("wrong words for sure")
    fresh = Page(client, address="192.0.2.9")
    assert await code_of(await fresh.keys()) == errors.LOCKED
    assert (await fresh.keys(init_data=sign())).status == 200


async def test_lock_ends_by_itself(page, monkeypatch):
    for _ in range(lockout.PER_ADDRESS):
        await page.keys("wrong words for sure")
    later = lockout.time.time() + lockout.PAUSE + 1
    monkeypatch.setattr(lockout.time, "time", lambda: later)
    assert (await page.keys()).status == 200


def test_one_ipv6_home_is_one_address():
    assert lockout.network_of("2001:db8::1") == lockout.network_of("2001:db8::ffff")
    assert lockout.network_of("not an address") == "unknown"


async def test_wrong_login_answers_like_a_wrong_password(page):
    first = await page.keys(login="someone")
    second = await page.keys("wrong words for sure")
    assert await first.json() == await second.json()


async def test_without_a_password_nobody_signs_in(page, context):
    context.settings.APP_FILE.unlink()
    assert await code_of(await page.keys()) == errors.NO_PASSWORD
    context.settings.APP_FILE.write_text("{}")
    assert await code_of(await page.keys("")) == errors.INVALID
    assert await code_of(await page.keys()) == errors.NO_PASSWORD


@pytest.mark.parametrize("origin", ["", "null", "https://evil.example"])
async def test_other_pages_cannot_post(client, origin):
    response = await Page(client, origin=origin).keys()
    assert await code_of(response) == errors.FORBIDDEN


async def test_revoked_and_made_up_sessions_are_refused(inside, paths):
    assert (await inside.get("/api/nothing")).status == 404
    devices.sign_out(paths)
    assert await code_of(await inside.get("/api/nothing")) == errors.SIGNED_OUT
    inside.cookies[cookies.SESSION] = "made-up"
    assert await code_of(await inside.get("/api/nothing")) == errors.SIGNED_OUT


async def test_damaged_device_file_signs_everyone_out(inside, paths):
    (paths.root / "app" / "devices.json").write_text('{"devices": [{}]')
    assert (await inside.get("/api/nothing")).status == 401


async def test_sessions_end_after_thirty_days(inside, monkeypatch):
    later = devices.time.time() + devices.SESSION_SECONDS + 1
    monkeypatch.setattr(devices.time, "time", lambda: later)
    assert (await inside.get("/api/nothing")).status == 401


def test_password_file_is_private_and_holds_no_password(context):
    file = context.settings.APP_FILE
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert PASSWORD not in file.read_text()
    assert password.problem("a", "x" * 13)
    assert not password.problem("a", "x" * 14)
