"""What happens to a run once its worker is done."""

import json
import shutil
from pathlib import Path

from ghost import control, files, followups, inbox, outbox, plans
from ghost.locales import t
from ghost.paths import StatePaths

TRACKED_KINDS = frozenset({"owner", "approved_plan"})


def finish(  # noqa: PLR0913
    paths: StatePaths,
    claimed: Path,
    name: str,
    report: str,
    *,
    outcome: str,
    as_plan: bool,
    head: str = "",
) -> None:
    paths.active_file.unlink(missing_ok=True)
    payload = json.loads(claimed.read_text())
    shutil.move(claimed, paths.runs_done / claimed.name)
    (paths.reports / f"{claimed.stem}.txt").write_text(report)
    if as_plan:
        plans.save(paths, claimed.stem, name, report, payload.get("items", []), head)
    elif outcome == "limit":
        hit = {"key": claimed.stem, "project": name, "text": report}
        hit["kind"] = payload.get("kind") or "owner"
        files.write_json(paths.limited / f"{claimed.stem}.json", hit)
    elif outcome != "skipped":
        line = t("report.line", name=name, report=report)
        outbox.put(
            paths,
            line,
            reply_to=payload.get("reply_to"),
            slot=paths.slot,
            run=claimed.stem,
        )
    if outcome == "ok" and payload.get("kind", "owner") in TRACKED_KINDS:
        ask = str(payload.get("text") or payload.get("plan") or "")
        followups.track(paths, claimed.stem, name, ask, report)


def hand_back(paths: StatePaths) -> None:
    """Messages that reached the inbox after the session closed go back on the stack."""
    for entry in inbox.close_live(paths):
        control.stack(paths, entry)
