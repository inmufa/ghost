"""Claude accounts the workers can run on; each one is a Claude config directory."""

import re
from pathlib import Path

from ghost import limits
from ghost.paths import StatePaths

DEFAULT_DIR = Path.home() / ".claude"
LIMIT_TEXT = re.compile(
    r"usage limit|rate limit|hit your (?:[\w-]+ )?limit|limit reached|limit will reset|"
    r"out of extra usage",
    re.IGNORECASE,
)
LIMIT_SCAN = 400
PARENT_VARS = frozenset(
    {
        "CLAUDECODE",
        "CLAUDE_CODE_CHILD_SESSION",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_CONFIG_DIR",
        "BOT_TOKEN",
    }
)


def active(paths: StatePaths, accounts: dict[str, Path]) -> str:
    try:
        name = paths.account_file.read_text().strip()
    except OSError:
        name = ""
    return name if name in accounts else next(iter(accounts))


def choose(paths: StatePaths, name: str) -> None:
    paths.account_file.write_text(name)


def next_of(name: str, accounts: dict[str, Path]) -> str:
    names = list(accounts)
    return names[(names.index(name) + 1) % len(names)] if name in names else names[0]


def env(directory: Path) -> dict[str, str]:
    """Extra environment for a worker on this account (none for the default one)."""
    if directory.expanduser() == DEFAULT_DIR:
        return {}
    return {"CLAUDE_CONFIG_DIR": str(directory.expanduser())}


def clean(source: dict[str, str]) -> dict[str, str]:
    """The environment without the bot token and traces of the Claude session that started us."""
    return {key: value for key, value in source.items() if key not in PARENT_VARS}


def usage(directory: Path) -> dict:
    return limits.current(directory.expanduser() / ".credentials.json")


def active_usage(paths: StatePaths, accounts: dict[str, Path]) -> dict:
    return usage(accounts[active(paths, accounts)])


def is_limit(text: str, *, error: bool) -> bool:
    """A result that says the account ran out of its plan limit."""
    head = text[:LIMIT_SCAN]
    return bool(LIMIT_TEXT.search(head)) and (error or len(text) < LIMIT_SCAN)
