"""Hidden Chrome with the owner's sign-ins, driven by small saved scripts."""

import fcntl
import importlib.util
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import Page, sync_playwright

from ghost.paths import StatePaths
from ghost.settings import get_settings
from ghost.sharing import needs, turn

SITES = {
    "hh": "https://hh.uz/account/login",
    "uzum": "https://uzum.uz/",
}
PRIVATE = 0o700
LOAD_MS = 30_000
SETTLE_MS = 5_000
MAX_TEXT = 12_000
MAX_LINKS = 80
NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
LINKS = """nodes => nodes.map(a => [a.innerText.trim().replace(/\\s+/g, ' '), a.href])
    .filter(([text, href]) => text && href.startsWith('http'))"""


class WebError(ValueError):
    pass


def address(site: str) -> str:
    """A preset's sign-in page, or the given web address."""
    url = SITES.get(site) or (site if "://" in site else f"https://{site}")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or "." not in parts.netloc:
        msg = f"not a site: {site}. Known: {', '.join(SITES)}, or a web address"
        raise WebError(msg)
    return url


@contextmanager
def _alone(profile: Path) -> Iterator[None]:
    """Chrome allows one process per profile; the last guard behind the line."""
    profile.mkdir(parents=True, exist_ok=True)
    profile.chmod(PRIVATE)
    with profile.with_name(profile.name + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            msg = "the browser is busy with another job; try again when it is done"
            raise WebError(msg) from error
        yield


@contextmanager
def opened(profile: Path, *, visible: bool = False) -> Iterator[Page]:
    """A page in this Chrome profile, once the chats before us are done with it."""
    state = StatePaths(get_settings().STATE_DIR)
    mine = turn.held(state, needs.hidden_browser(profile))
    with mine, _alone(profile), sync_playwright() as driver:
        context = driver.chromium.launch_persistent_context(
            profile, channel="chrome", headless=not visible, no_viewport=visible
        )
        context.set_default_timeout(LOAD_MS)
        try:
            yield context.pages[0] if context.pages else context.new_page()
        finally:
            context.close()


def visit(page: Page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=SETTLE_MS)
    except BrowserError:
        return  # Pages that keep a connection open never become idle.


def sign_in(profile: Path, site: str) -> None:
    """A visible window for the owner; it ends when they close it."""
    url = address(site)
    with opened(profile, visible=True) as page:
        page.goto(url, wait_until="domcontentloaded")
        page.context.wait_for_event("close", timeout=0)


def read(profile: Path, url: str, *, links: bool = False) -> str:
    with opened(profile) as page:
        visit(page, address(url))
        text = re.sub(r"\n\s*\n+", "\n", page.inner_text("body")).strip()
        lines = [f"{page.title()} | {page.url}", text[:MAX_TEXT]]
        if len(text) > MAX_TEXT:
            lines.append(f"[cut, {len(text)} characters in all]")
        if links:
            found = dict.fromkeys(map(tuple, page.eval_on_selector_all("a", LINKS)))
            lines += [f"{name} -> {href}" for name, href in list(found)[:MAX_LINKS]]
        return "\n".join(lines)


def scripts(folder: Path) -> list[str]:
    """Every saved script with the first line of its description."""
    rows = []
    for file in sorted(folder.glob("*.py")):
        about = re.match(r'\s*"""(.+?)(?:"""|\n|$)', file.read_text())
        rows.append(f"{file.stem} | {about.group(1).strip() if about else ''}")
    return rows


def run(profile: Path, folder: Path, name: str, args: list[str]) -> str:
    """Call `run(page, args)` of a saved script and return what it returns."""
    file = folder / f"{name}.py"
    if not NAME.fullmatch(name) or not file.exists():
        msg = f"no saved script '{name}' in {folder}"
        raise WebError(msg)
    spec = importlib.util.spec_from_file_location(f"web_{name}", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with opened(profile) as page:
        return str(module.run(page, args) or "done")
