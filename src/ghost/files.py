"""State files that another process reads while we write them."""

import contextlib
import json
import os
from pathlib import Path
from typing import Any


def write(target: Path, text: str) -> None:
    """Replace the file in one step, so a reader never sees half of it."""
    staging = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    staging.write_text(text)
    staging.replace(target)


def write_json(target: Path, body: Any) -> None:
    write(target, json.dumps(body, ensure_ascii=False))


def stamps(folder: Path, pattern: str) -> list[tuple[str, int]]:
    """Differs as soon as a matching file comes, goes or is written again."""
    found = []
    for one in folder.glob(pattern):
        with contextlib.suppress(FileNotFoundError):
            found.append((one.name, one.stat().st_mtime_ns))
    return sorted(found)
