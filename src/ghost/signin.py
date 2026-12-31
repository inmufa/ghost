"""Sign-in with an emailed code that the owner taps in Telegram."""

import queue
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import Page

from ghost import web

CODE_LENGTH = 4
CODE_WAIT_SECONDS = 600
STEP_MS = 15_000
CHECK_MS = 500
CHECKS = 30
SUBMIT = "[data-qa=submit-button]"
BY_EMAIL = "[data-qa^=credential-type-email]"
EMAIL_FIELD = "input[type=text]:visible, input[type=email]:visible"
CODE_STEP = "text=/Введите код|Enter the code/i"


@dataclass
class Pad:
    """Digits typed so far; the browser thread waits for the whole code."""

    digits: str = ""
    message_id: int = 0
    codes: queue.Queue[str] = field(default_factory=lambda: queue.Queue(maxsize=1))

    @property
    def closed(self) -> bool:
        return self.codes.full() or len(self.digits) == CODE_LENGTH

    def press(self, key: str) -> None:
        if self.closed:
            return
        if key == "back":
            self.digits = self.digits[:-1]
        elif key == "cancel":
            self.codes.put_nowait("")
        elif len(key) == 1 and key.isdecimal():
            self.digits += key
            if len(self.digits) == CODE_LENGTH:
                self.codes.put_nowait(self.digits)

    def wait(self) -> str:
        """The code, or nothing if the owner cancelled or did not come."""
        try:
            return self.codes.get(timeout=CODE_WAIT_SECONDS)
        except queue.Empty:
            return ""


def _signed_in(page: Page) -> bool:
    return any(
        cookie["name"] == "hhrole" and cookie["value"] == "applicant"
        for cookie in page.context.cookies()
    )


def _request_code(page: Page, email: str) -> None:
    page.click(SUBMIT)
    page.locator(BY_EMAIL).check(force=True)
    page.locator(EMAIL_FIELD).last.fill(email)
    page.click(SUBMIT)
    page.wait_for_selector(CODE_STEP)


def hh(profile: Path, email: str, code: Callable[[], str]) -> str:
    """Sign in to hh.uz; `code` is called once the site has sent one."""
    with web.opened(profile) as page:
        page.set_default_timeout(STEP_MS)
        try:
            web.visit(page, web.SITES["hh"])
            if _signed_in(page):
                return "already"
            _request_code(page, email)
        except BrowserError:
            return "changed"
        digits = code()
        if not digits:
            return "cancelled"
        page.keyboard.type(digits)
        for _ in range(CHECKS):
            if _signed_in(page):
                return "done"
            page.wait_for_timeout(CHECK_MS)
        return "wrong"
