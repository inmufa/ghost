"""The button that opens the app, on the newest build and at the right task."""

from urllib.parse import urlencode

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from ghost.locales import t
from ghost.settings import Settings


def page_version(settings: Settings) -> str:
    """Changes with every build of the page, empty without one."""
    page = settings.APP_PAGES / "index.html"
    return str(int(page.stat().st_mtime)) if page.exists() else ""


def entry_url(settings: Settings, task: str = "") -> str:
    """Telegram keeps old pages by address, so each build gets its own."""
    version = page_version(settings)
    query = {"v": version} if version else {}
    if task:
        query["task"] = task
    url = settings.APP_URL.rstrip("/") + "/"
    return f"{url}?{urlencode(query)}" if query else url


def open_button(settings: Settings, task: str = "") -> InlineKeyboardButton:
    web_app = WebAppInfo(url=entry_url(settings, task))
    return InlineKeyboardButton(text=t("app.open"), web_app=web_app)


def with_open(
    settings: Settings, keyboard: InlineKeyboardMarkup, task: str
) -> InlineKeyboardMarkup:
    """Where the app is the chat, every alert also leads into it."""
    if settings.has_chat:
        return keyboard
    rows = [*keyboard.inline_keyboard, [open_button(settings, task)]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def open_keyboard(settings: Settings, task: str = "") -> InlineKeyboardMarkup | None:
    """None without an app: Telegram refuses a button that has no address."""
    if not settings.APP_URL:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[open_button(settings, task)]])
