"""Which shared tools a call needs. Names that differ do not wait for each other."""

import hashlib
import re
from collections.abc import Callable
from pathlib import Path

COMPUTER = "computer"
BROWSER, TELEGRAM = "browser-", "telegram-"
OWN_BROWSER = f"{BROWSER}own-"
ACCOUNTS = ("main", "second", "third")
# A person's screen and an open page are used in many short steps with thought in
# between; another chat must not step in there.
KEEP = 60
SCREEN_BROWSERS = ("chrome", "browser", "playwright", "puppeteer")
_LABELS = {COMPUTER: "computer control", BROWSER: "the browser", TELEGRAM: "Telegram"}

_START = r"(?:^|[;&|(\n]\s*)(?:[^\s;&|(]*/)?"
_GHOST_WEB = re.compile(r"\bghost(?:\.cli)?\s+web\s+(?:read|run|login)\b")
_COMPUTER = re.compile(
    rf"{_START}(?:cliclick|xdotool|ydotool)\b"
    rf"|{_START}osascript\b[\s\S]*(?:System Events|keystroke|key code)"
)
_RUNNER = r"(?:(?<!\S)\S*python[\d.]*|\buv run|\$\{?\w+\}?)[\"']?\s+(?:-[a-zA-Z]\s+)*"
_SCRIPT = re.compile(rf"{_RUNNER}[\"']?([^\s\"';|&]+\.py)\b")
_INLINE = re.compile(r"python[\d.]*[\"']?\s+(?:-c\b|-\s|-?\s*<<)")
_FOLDER = re.compile(r"\bcd\s+[\"']?([^\s\"';|&]+)")
_USES_TELEGRAM = re.compile(r"\bfrom tg import|\bimport tg\b|\btelethon\b")
_USES_LINKEDIN = re.compile(r"\bfrom li import|\bimport li\b|\blinkedin_api\b")
_ACCOUNT = re.compile(r"get_client\(\s*(?:account\s*=\s*)?([^)]*?)\s*\)")


def hidden_browser(profile: Path) -> str:
    """Chrome takes one process per profile, so each profile has its own line."""
    path = str(profile.expanduser().resolve())
    return OWN_BROWSER + hashlib.sha256(path.encode()).hexdigest()[:12]


def is_own_browser(tool: str) -> bool:
    return tool.startswith(OWN_BROWSER)


def label(tool: str) -> str:
    return next(text for name, text in _LABELS.items() if tool.startswith(name))


def keep(tool: str) -> float:
    return KEEP if tool == COMPUTER or tool.startswith(f"{BROWSER}mcp-") else 0


def of_call(
    name: str, args: dict, *, cwd: Path, profile: Callable[[], Path]
) -> list[str]:
    """Always in the same order, so two chats never wait for each other in a ring."""
    if name == "Bash":
        return sorted(_of_command(str(args.get("command", "")), cwd, profile))
    return sorted(_of_connector(name))


def _of_connector(name: str) -> set[str]:
    if not name.startswith("mcp__"):
        return set()
    server = name.split("__")[1].lower()
    if any(word in server for word in SCREEN_BROWSERS):
        return {f"{BROWSER}mcp-{re.sub(r'[^a-z0-9]+', '-', server)}"}
    if "computer" in server:
        return {COMPUTER}
    return _accounts("") if "telegram" in server else set()


def _of_command(command: str, cwd: Path, profile: Callable[[], Path]) -> set[str]:
    found = {hidden_browser(profile())} if _GHOST_WEB.search(command) else set()
    if _COMPUTER.search(command):
        found.add(COMPUTER)
    for code in _code(command, cwd):
        if _USES_TELEGRAM.search(code):
            found |= _accounts(code)
        if _USES_LINKEDIN.search(code):
            found.add(f"{BROWSER}linkedin")
    return found


def _code(command: str, cwd: Path) -> list[str]:
    """The Python a command runs: written in it, or in the scripts it starts."""
    scripts = _SCRIPT.findall(command)
    is_inline = _INLINE.search(command) or (scripts and "<<" in command)
    found = [command] if is_inline else []
    folders = [cwd, *(cwd / Path(one).expanduser() for one in _FOLDER.findall(command))]
    for script in scripts:
        for folder in folders:
            try:
                found.append((folder / Path(script).expanduser()).read_text())
            except (OSError, ValueError, RuntimeError):
                continue
    return found


def _accounts(code: str) -> set[str]:
    """The accounts the code names; all of them when it does not say which."""
    named = {
        (given or ACCOUNTS[0]).strip("\"'") for given in _ACCOUNT.findall(code)
    } or set(ACCOUNTS)
    chosen = named if named <= set(ACCOUNTS) else ACCOUNTS
    return {f"{TELEGRAM}{account}" for account in chosen}
