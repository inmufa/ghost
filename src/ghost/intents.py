import json
import time

from ghost.paths import StatePaths

COOLDOWN = 3600
FIRE_LIMIT = 5
LIFETIME = 30 * 86400


def _load(paths: StatePaths) -> list[dict]:
    if not paths.intents.exists():
        return []
    return json.loads(paths.intents.read_text())


def _save(paths: StatePaths, rows: list[dict]) -> None:
    paths.intents.write_text(json.dumps(rows, ensure_ascii=False))


def add(paths: StatePaths, word: str, message: str, now: float | None = None) -> None:
    moment = time.time() if now is None else now
    row = {
        "word": word.lower(),
        "message": message,
        "fired": 0,
        "last": -COOLDOWN,
        "expires": moment + LIFETIME,
    }
    _save(paths, [*_load(paths), row])


def listing(paths: StatePaths) -> list[dict]:
    return _load(paths)


def remove(paths: StatePaths, index: int) -> bool:
    rows = _load(paths)
    if not 1 <= index <= len(rows):
        return False
    del rows[index - 1]
    _save(paths, rows)
    return True


def fire(paths: StatePaths, text: str, now: float | None = None) -> list[dict]:
    moment = time.time() if now is None else now
    rows = [row for row in _load(paths) if row["expires"] > moment]
    hits = []
    lowered = text.lower()
    for row in rows:
        ready = moment - row["last"] >= COOLDOWN and row["fired"] < FIRE_LIMIT
        if row["word"] in lowered and ready:
            row["fired"] += 1
            row["last"] = moment
            hits.append(row)
    _save(paths, [row for row in rows if row["fired"] < FIRE_LIMIT])
    return hits
