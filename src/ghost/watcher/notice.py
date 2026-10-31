from ghost import control, outbox, runner
from ghost.locales import t
from ghost.paths import StatePaths

PREVIEW_CHARS = 80
MAX_LINES = 5


def _line(item: dict) -> str:
    sender = item.get("from") or item.get("title") or item["src"]
    text = item["text"][:PREVIEW_CHARS].replace("\n", " ")
    return t("seen.line", sender=sender, text=text)


def _state(paths: StatePaths) -> str:
    if control.is_paused(paths):
        return t("seen.paused")
    return t("seen.queued") if runner.is_busy(paths) else t("seen.starting")


def spotted(paths: StatePaths, project: str, items: list[dict]) -> None:
    lines = [_line(item) for item in items[:MAX_LINES]]
    if len(items) > MAX_LINES:
        lines.append(t("seen.more", count=len(items) - MAX_LINES))
    text = t(
        "seen",
        project=project,
        count=len(items),
        lines="\n".join(lines),
        state=_state(paths),
    )
    outbox.put(paths, text)
