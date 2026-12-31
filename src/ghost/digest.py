import json
import time
from datetime import datetime

from ghost import files, ledger, outbox
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.reminders import TZ

SLOT_HOURS = (8, 20)
MAX_LINES = 15
UNSETTLED = {"plan", "timeout", "empty", "crashed", "failed", "limit"}


def current_slot(now: float) -> str | None:
    moment = datetime.fromtimestamp(now, TZ)
    passed = [hour for hour in SLOT_HOURS if moment.hour >= hour]
    return f"{moment:%Y-%m-%d}-{max(passed):02d}" if passed else None


def _last(paths: StatePaths) -> dict:
    if not paths.digest_state.exists():
        return {"slot": "", "since": 0.0}
    return json.loads(paths.digest_state.read_text())


def tick(paths: StatePaths, now: float | None = None) -> bool:
    moment = time.time() if now is None else now
    slot = current_slot(moment)
    state = _last(paths)
    if slot is None or state["slot"] == slot:
        return False
    rows = [
        task
        for task in ledger.recent(paths, 200)
        if task.created > state["since"] and task.status in UNSETTLED
    ]
    files.write_json(paths.digest_state, {"slot": slot, "since": moment})
    if not rows:
        return False
    lines = [
        t(
            "digest.line",
            project=task.project,
            kind=task.kind,
            summary=task.summary,
            status=t(f"status.{task.status}"),
        )
        for task in rows[-MAX_LINES:]
    ]
    outbox.put(paths, t("digest.head", slot=slot, lines="\n".join(lines)))
    return True
