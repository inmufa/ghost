import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from urllib.parse import urlencode

import pytest
from aiohttp.test_utils import TestClient, TestServer

from ghost.app.access import cookies, devices, password
from ghost.app.context import Context
from ghost.app.server import build
from ghost.projects import ProjectRegistry
from ghost.settings import Settings

OWNER = 1120883710
TOKEN = "42:made-up-token-for-tests"
LOGIN, PASSWORD = "ghost-owner", "made up words for tests"
ORIGIN = "https://ghost.example"


@dataclass
class FakeBot:
    token: str = TOKEN
    sent: list[dict] = field(default_factory=list)

    async def send_message(self, chat_id, text, **extra):
        self.sent.append({"chat_id": chat_id, "text": text, **extra})


def sign(user=OWNER, *, age=0, token=TOKEN, **extra) -> str:
    """The initData Telegram would send for this account."""
    fields = {
        "auth_date": str(int(time.time() - age)),
        "query_id": "q",
        "user": json.dumps({"id": user, "first_name": "A"}),
        **extra,
    }
    text = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    mark = hmac.new(secret, text.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": mark})


class Page:
    """A browser on our page: sends the right Origin and keeps its cookies by hand."""

    def __init__(self, client: TestClient, origin: str = ORIGIN, address="203.0.113.7"):
        self.client, self.origin, self.address = client, origin, address
        self.cookies: dict[str, str] = {}

    def _headers(self, extra: dict | None) -> dict:
        jar = "; ".join(f"{name}={value}" for name, value in self.cookies.items())
        return {
            "Origin": self.origin,
            "X-Real-IP": self.address,
            "Cookie": jar,
            **(extra or {}),
        }

    async def ask(self, method: str, path: str, *, headers=None, **extra):
        response = await self.client.request(
            method, path, headers=self._headers(headers), **extra
        )
        for line in response.headers.getall("Set-Cookie", []):
            name, value = line.split(";")[0].split("=", 1)
            self.cookies[name] = value
        return response

    async def get(self, path: str, **extra):
        return await self.ask("GET", path, **extra)

    async def post(self, path: str, body=None, **extra):
        return await self.ask("POST", path, json=body or {}, **extra)

    async def keys(self, secret=PASSWORD, login=LOGIN, **extra):
        body = {"login": login, "password": secret, **extra}
        return await self.post("/api/door/keys", body)


@pytest.fixture
def cheap_scrypt(monkeypatch):
    monkeypatch.setattr(password, "COST", {"n": 16, "r": 8, "p": 1})


@pytest.fixture
def context(paths, settings_for, tmp_path, cheap_scrypt, monkeypatch):
    projects = tmp_path / "projects.json"
    projects.write_text("{}")
    # The real list belongs to the running bot; a test must not reach it.
    monkeypatch.setattr(Settings, "projects_file", projects)
    settings = settings_for(paths)
    settings.APP_URL = ORIGIN
    settings.APP_FILE = tmp_path / "config" / "app.json"
    settings.APP_PAGES = tmp_path / "pages"
    password.save(settings.APP_FILE, LOGIN, PASSWORD)
    return Context(FakeBot(), settings, paths, ProjectRegistry(projects))


@pytest.fixture
async def client(context):
    async with TestClient(TestServer(build(context))) as running:
        yield running


@pytest.fixture
def page(client):
    return Page(client)


@pytest.fixture
def inside(client, paths):
    """A page on a device that is already signed in."""
    signed = Page(client)
    signed.cookies[cookies.SESSION] = devices.sign_in(paths, "Safari on Mac")
    return signed


async def code_of(response) -> int:
    return (await response.json())[0]["code"]
