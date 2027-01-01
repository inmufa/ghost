"""Is the process that took a tool still the same living one?"""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

PS_TIMEOUT = 10
# Counted after the command name, which may itself hold spaces and brackets.
_STATE, _STARTED = 0, 19


@dataclass(frozen=True)
class Process:
    pid: int
    born: str

    @property
    def is_alive(self) -> bool:
        """A number is given out again after its process ends, so the birth counts."""
        return bool(self.born) and _born(self.pid) == self.born


def of(pid: int) -> Process:
    return Process(pid, _born(pid))


def _born(pid: int) -> str:
    """When the process started, empty once it has ended."""
    stat = Path(f"/proc/{pid}/stat")
    if stat.exists():
        try:
            fields = stat.read_text().rpartition(")")[2].split()
        except OSError:
            return ""
        return "" if fields[_STATE] == "Z" else fields[_STARTED]
    shown = subprocess.run(  # noqa: S603
        ["ps", "-o", "stat=", "-o", "lstart=", "-p", str(pid)],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=PS_TIMEOUT,
        env={**os.environ, "LC_ALL": "C", "TZ": "UTC"},
    )
    state, _, started = shown.stdout.strip().partition(" ")
    return "" if state.startswith("Z") else started.strip()
