import time
from pathlib import Path

from ghost.paths import StatePaths

NOISE_PREFIXES = ("Permission allow rule", "Warning: no stdin")
CHUNK = 3900


def clean(text: str) -> str:
    kept = [line for line in text.splitlines() if not line.startswith(NOISE_PREFIXES)]
    return "\n".join(kept).strip()


def put(paths: StatePaths, text: str, reply_to: int | None = None) -> Path:
    body = clean(text)
    target = paths.outbox / f"{time.time_ns()}.txt"
    if reply_to:
        target.with_suffix(".reply").write_text(str(reply_to))
    staging = target.with_suffix(".tmp")
    staging.write_text(body)
    staging.rename(target)
    return target


def waiting(paths: StatePaths) -> list[Path]:
    return sorted(paths.outbox.glob("*.txt"))


def chunks(text: str) -> list[str]:
    return [text[i : i + CHUNK] for i in range(0, len(text), CHUNK)] or [""]


def reply_of(file: Path) -> int | None:
    marker = file.with_suffix(".reply")
    if not marker.exists():
        return None
    value = marker.read_text().strip()
    return int(value) if value.isdigit() else None
