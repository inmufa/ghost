"""The button that opens the app, on the newest build and at the right task."""

from urllib.parse import urlencode

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from ghost.locales import t
from ghost.settings import Settings


def entry_url(settings: Settings, task: str = "") -> str:
    """Telegram keeps old pages by address, so each build gets its own."""
    page = settings.APP_PAGES / "index.html"
    query = {"v": str(int(page.stat().st_mtime))} if page.exists() else {}
    if task:
        query["task"] = task
    url = settings.APP_URL.rstrip("/") + "/"
    return f"{url}?{urlencode(query)}" if query else url


def open_button(settings: Settings, task: str = "") -> InlineKeyboardButton:
    web_app = WebAppInfo(url=entry_url(settings, task))
    return InlineKeyboardButton(text=t("app.open"), web_app=web_app)


def open_keyboard(settings: Settings, task: str = "") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[open_button(settings, task)]])
