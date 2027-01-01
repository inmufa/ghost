import time
from pathlib import Path

import pytest

from ghost.sharing import needs

PROFILE = Path("/home/owner/browser")
OWN = needs.hidden_browser(PROFILE)
ALL = ["telegram-main", "telegram-second", "telegram-third"]


def bash(command, cwd=Path("/")):
    return needs.of_call("Bash", {"command": command}, cwd=cwd, profile=lambda: PROFILE)


def connector(name):
    return needs.of_call(name, {}, cwd=Path("/"), profile=lambda: PROFILE)


@pytest.mark.parametrize(
    ("name", "tools"),
    [
        ("mcp__computer-use__left_click", ["computer"]),
        ("mcp__claude-in-chrome__computer", ["browser-mcp-claude-in-chrome"]),
        ("mcp__playwright__browser_click", ["browser-mcp-playwright"]),
        ("mcp__telegram__send", ALL),
        ("mcp__exa__web_search_exa", []),
        ("Read", []),
    ],
)
def test_connectors(name, tools):
    assert connector(name) == tools


@pytest.mark.parametrize(
    "command",
    [
        "ghost web read hh.uz",
        "cd /tmp && ghost web run shop_price 1",
        "/venv/bin/python -m ghost.cli web read hh.uz",
    ],
)
def test_the_own_browser(command):
    assert bash(command) == [OWN]


@pytest.mark.parametrize(
    "command",
    ["ghost web ls", "ghost tasks", "git status", "cat send.py", "grep -n telethon x"],
)
def test_other_commands_need_nothing(command, tmp_path):
    (tmp_path / "send.py").write_text("from tg import get_client\nget_client()\n")
    assert bash(command, tmp_path) == []


@pytest.mark.parametrize(
    "command",
    [
        "cliclick c:10,10",
        "sleep 1; xdotool key Return",
        'osascript -e \'tell application "System Events" to keystroke "a"\'',
    ],
)
def test_computer_control(command):
    assert bash(command) == ["computer"]


@pytest.mark.parametrize(
    ("code", "tools"),
    [
        ("from tg import get_client\nget_client()", ["telegram-main"]),
        ("from tg import get_client\nget_client('third')", ["telegram-third"]),
        (
            'from tg import get_client\nget_client("main"), get_client("second")',
            ["telegram-main", "telegram-second"],
        ),
        ("from tg import get_client\nget_client(name)", ALL),
        ("from telethon import TelegramClient", ALL),
        ("from li import get_client\nget_client()", ["browser-linkedin"]),
        ("print('hi')", []),
    ],
)
@pytest.mark.parametrize(
    "command",
    [
        "python job.py",
        ".venv/bin/python3.12 -u job.py",
        "uv run job.py --all",
        'cd "{folder}" && uv run python "job.py"',
        "PY=python; $PY {folder}/job.py",
    ],
)
def test_scripts_are_known_by_what_they_open(code, tools, command, tmp_path):
    (tmp_path / "job.py").write_text(code)
    cwd = Path("/") if "{folder}" in command else tmp_path
    assert bash(command.format(folder=tmp_path), cwd) == tools


@pytest.mark.parametrize(
    "command",
    [
        "python - <<'E'\nfrom tg import get_client\nget_client('second')\nE",
        "python -c \"from tg import get_client; get_client('second')\"",
        (
            "cat > a.py <<'E'\nfrom tg import get_client\n"
            "get_client('second')\nE\npython a.py"
        ),
    ],
)
def test_code_written_in_the_command(command):
    assert bash(command) == ["telegram-second"]


def test_each_profile_has_its_own_line():
    assert needs.hidden_browser(Path("/a")) != needs.hidden_browser(Path("/b"))


def test_only_a_shared_screen_is_kept_between_steps():
    assert needs.keep("computer") == needs.keep("browser-mcp-chrome") == needs.KEEP
    assert needs.keep(OWN) == needs.keep("telegram-main") == 0


def test_labels():
    assert needs.label(OWN) == "the browser"
    assert needs.label("telegram-main") == "Telegram"
    assert needs.label("computer") == "computer control"


@pytest.mark.parametrize("piece", ["A", "python", "$", "(/", "; "])
def test_a_very_long_command_is_read_at_once(piece):
    started = time.monotonic()
    bash("echo " + piece * (200_000 // len(piece)))
    assert time.monotonic() - started < 1
