"""Keep the way open from the server to the app on this Mac."""

import logging
import subprocess
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from ghost import outbox
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

log = logging.getLogger(__name__)
PAUSE = 10
SERVER_PORT = 8765  # where nginx looks for the app
OPTIONS = (
    "BatchMode=yes",
    "ConnectTimeout=10",
    "ControlPath=none",
    "ExitOnForwardFailure=yes",
    "ServerAliveCountMax=3",
    "ServerAliveInterval=15",
    "StrictHostKeyChecking=yes",
)
# What ssh says -> (what the owner is told, seconds it may heal by itself).
# The server needs up to a minute to give the port back after the Mac slept.
TROUBLES = {
    "remote port forwarding failed": ("tunnel.port_taken", 180),
    "Permission denied": ("tunnel.refused", 0),
    "Host key verification failed": ("tunnel.stranger", 0),
    "REMOTE HOST IDENTIFICATION HAS CHANGED": ("tunnel.stranger", 0),
}


def command(settings: Settings) -> list[str]:
    options = [part for option in OPTIONS for part in ("-o", option)]
    way = f"127.0.0.1:{SERVER_PORT}:127.0.0.1:{settings.APP_PORT}"
    return ["ssh", "-N", "-T", *options, "-R", way, settings.TUNNEL_SERVER]


def trouble_in(line: str) -> str:
    return next((mark for mark in TROUBLES if mark in line), "")


@dataclass
class Alarm:
    """Tells the owner once about a trouble that does not go away by itself."""

    tell: Callable[[str], object]
    now: Callable[[], float] = time.time
    mark: str = ""
    since: float = 0
    told: bool = False

    def heard(self, mark: str) -> None:
        if not mark:
            self.mark, self.told = "", False
            return
        if mark != self.mark:
            self.mark, self.since, self.told = mark, self.now(), False
        text, patience = TROUBLES[mark]
        if not self.told and self.now() - self.since >= patience:
            self.told = True
            self.tell(t(text))


def _run(ssh: list[str]) -> Iterable[str]:
    with subprocess.Popen(  # noqa: S603
        ssh, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
    ) as process:
        yield from process.stderr or ()
    yield f"ssh ended with code {process.returncode}"


def once(ssh: list[str], alarm: Alarm) -> None:
    """One connection, from its start until it ends."""
    found = ""
    for line in _run(ssh):
        log.info("%s", line.rstrip())
        found = found or trouble_in(line)
    alarm.heard(found)


def job(text: str, python: str, log: Path, root: Path) -> str:
    """The launchd job with this Mac's own paths in it."""
    names = {"__PYTHON__": python, "__LOG__": str(log), "__ROOT__": str(root)}
    for name, value in names.items():
        text = text.replace(name, escape(value))
    return text


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    settings = Settings()
    paths = StatePaths(settings.STATE_DIR)
    alarm = Alarm(lambda text: outbox.put(paths, text))
    log.info("opening the way from %s", settings.TUNNEL_SERVER)
    while True:
        once(command(settings), alarm)
        time.sleep(PAUSE)


if __name__ == "__main__":
    main()
