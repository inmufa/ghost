"""Run the bot always: a launchd agent on macOS, a systemd user unit on Linux."""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from ghost import tunnel
from ghost.settings import ROOT, Settings

LABEL = "com.ghost.bot"
TUNNEL = "com.ghost.tunnel"
AGENTS = Path.home() / "Library" / "LaunchAgents"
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


def _stop_agent(label: str) -> None:
    subprocess.run(  # noqa: S603
        ["launchctl", "bootout", f"gui/{os.getuid()}/{label}"],  # noqa: S607
        capture_output=True,
        check=False,
    )


def _start_agent(label: str, body: bytes) -> None:
    file = AGENTS / f"{label}.plist"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(body)
    _stop_agent(label)
    subprocess.run(  # noqa: S603
        ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(file)],  # noqa: S607
        check=True,
    )


def _launchd() -> str:
    log = Settings().STATE_DIR / "bot.log"
    _start_agent(LABEL, plistlib.dumps(agent(sys.executable, log)))
    return f"The bot runs now and after every login. Log: {log}"


def tunnel_on() -> str:
    """Open the way from the server to the app, now and after every login."""
    if sys.platform != "darwin":
        reason = "the tunnel is for a Mac; on the server nginx is enough"
        raise ValueError(reason)
    log = Settings().STATE_DIR / "tunnel.log"
    source = ROOT / "launchd" / f"{TUNNEL}.plist"
    body = tunnel.job(source.read_text(), sys.executable, log, ROOT)
    _start_agent(TUNNEL, body.encode())
    return f"The tunnel is open now and after every login. Log: {log}"


def tunnel_off() -> str:
    _stop_agent(TUNNEL)
    (AGENTS / f"{TUNNEL}.plist").unlink(missing_ok=True)
    return "The tunnel is closed and stays closed."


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
