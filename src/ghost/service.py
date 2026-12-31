"""Run the bot always: a launchd agent on macOS, a systemd user unit on Linux."""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from ghost.settings import ROOT, Settings

LABEL = "com.ghost.bot"
AGENT = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LINK = Path.home() / ".local" / "bin" / "ghost"
TOOLS = ("claude", "git", "gh", "glab", "uv", "ffmpeg", "node")
SYSTEM_PATH = ("/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin")


def search_path() -> str:
    """The folders of the tools that tasks use, then the system ones."""
    found = [str(Path(p).parent) for name in TOOLS if (p := shutil.which(name))]
    return ":".join(dict.fromkeys([str(LINK.parent), *found, *SYSTEM_PATH]))


def agent(python: str, log: Path) -> dict:
    return {
        "Label": LABEL,
        "ProgramArguments": [python, "-m", "ghost.bot"],
        "EnvironmentVariables": {"PATH": search_path(), "LANG": "en_US.UTF-8"},
        "WorkingDirectory": str(ROOT),
        "RunAtLoad": True,
        "KeepAlive": True,
        "AbandonProcessGroup": True,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
    }


def _launchd() -> str:
    log = Settings().STATE_DIR / "bot.log"
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps(agent(sys.executable, log)))
    domain = f"gui/{os.getuid()}"
    subprocess.run(  # noqa: S603
        ["launchctl", "bootout", f"{domain}/{LABEL}"],  # noqa: S607
        capture_output=True,
        check=False,
    )
    subprocess.run(  # noqa: S603
        ["launchctl", "bootstrap", domain, str(AGENT)],  # noqa: S607
        check=True,
    )
    return f"The bot runs now and after every login. Log: {log}"


def _systemd() -> str:
    script = str(ROOT / "systemd" / "install.sh")
    subprocess.run(["bash", script], check=True)  # noqa: S603, S607
    return "The bot runs now and after every boot."


def link_command() -> None:
    """Make `ghost` available in every terminal and to the sessions."""
    LINK.parent.mkdir(parents=True, exist_ok=True)
    LINK.unlink(missing_ok=True)
    LINK.symlink_to(Path(sys.executable).parent / "ghost")


def install() -> str:
    link_command()
    return _launchd() if sys.platform == "darwin" else _systemd()
