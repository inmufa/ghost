import json
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ghost import files
from ghost.paths import StatePaths

TZ = ZoneInfo("Asia/Tashkent")
RELATIVE = re.compile(r"^in\s+(\d+)\s*([mhd])\b\s*(.+)$", re.IGNORECASE | re.DOTALL)
CLOCK = re.compile(r"^(\d{1,2}):(\d{2})\s+(.+)$", re.DOTALL)
HOURS, MINUTES = 24, 60
UNITS = {"m": 60, "h": 3600, "d": 86400}


def parse(text: str, now: float) -> tuple[float, str] | None:
    body = text.strip()
    if match := RELATIVE.match(body):
        amount, unit, what = match.groups()
        return now + int(amount) * UNITS[unit.lower()], what.strip()
    if match := CLOCK.match(body):
        hour, minute, what = int(match[1]), int(match[2]), match[3].strip()
        if hour >= HOURS or minute >= MINUTES:
            return None
        moment = datetime.fromtimestamp(now, TZ).replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )
        if moment.timestamp() <= now:
            moment += timedelta(days=1)
        return moment.timestamp(), what
    return None


def _load(paths: StatePaths) -> list[dict]:
    if not paths.reminders.exists():
        return []
    return json.loads(paths.reminders.read_text())


def _save(paths: StatePaths, rows: list[dict]) -> None:
    files.write_json(paths.reminders, rows)


def add(paths: StatePaths, due: float, text: str) -> None:
    _save(paths, [*_load(paths), {"due": due, "text": text}])


def waiting(paths: StatePaths) -> list[dict]:
    return sorted(_load(paths), key=lambda row: row["due"])


def forget(paths: StatePaths, number: int) -> dict | None:
    """Drop one by its place in the list of `waiting`, counted from 1."""
    rows = waiting(paths)
    if not 1 <= number <= len(rows):
        return None
    gone = rows.pop(number - 1)
    _save(paths, rows)
    return gone


def pop_due(paths: StatePaths, now: float | None = None) -> list[dict]:
    moment = time.time() if now is None else now
    rows = _load(paths)
    due = [row for row in rows if row["due"] <= moment]
    if due:
        _save(paths, [row for row in rows if row["due"] > moment])
    return due


def when(row: dict) -> str:
    return datetime.fromtimestamp(row["due"], TZ).strftime("%d.%m %H:%M")
