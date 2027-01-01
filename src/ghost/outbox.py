from pathlib import Path

from ghost import keys, talk
from ghost.paths import StatePaths

NOISE_PREFIXES = ("Permission allow rule", "Warning: no stdin")
CHUNK = 3600
SIDES = (".reply", ".slot", ".run", ".parts")


def clean(text: str) -> str:
    kept = [line for line in text.splitlines() if not line.startswith(NOISE_PREFIXES)]
    return "\n".join(kept).strip()


def put(
    paths: StatePaths,
    text: str,
    reply_to: int | None = None,
    slot: str = "",
    run: str = "",
) -> Path:
    body = clean(text)
    target = paths.outbox / f"{keys.new()}.txt"
    if reply_to:
        target.with_suffix(".reply").write_text(str(reply_to))
    if slot:
        target.with_suffix(".slot").write_text(slot)
    if run:
        target.with_suffix(".run").write_text(run)
    staging = target.with_suffix(".tmp")
    staging.write_text(body)
    staging.rename(target)
    if slot:
        talk.add(paths, slot, "ghost", body)
    return target


def text_of(file: Path) -> str:
    return file.read_text().strip()


def slot_of(file: Path) -> str:
    return _side(file, ".slot")


def waiting(paths: StatePaths) -> list[Path]:
    return sorted(paths.outbox.glob("*.txt"))


def chunks(text: str) -> list[str]:
    """Pieces that fit one message, cut at a paragraph, line or word if possible."""
    pieces = []
    while len(text) > CHUNK:
        cuts = (text.rfind(mark, CHUNK // 2, CHUNK) for mark in ("\n\n", "\n", " "))
        cut = next((found for found in cuts if found > 0), CHUNK)
        pieces.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return [*pieces, text]


def _side(file: Path, suffix: str) -> str:
    side = file.with_suffix(suffix)
    return side.read_text().strip() if side.exists() else ""


def run_of(file: Path) -> str:
    """The run this answer belongs to, empty for other notices."""
    return _side(file, ".run")


def sent_parts(file: Path) -> int:
    """How many parts already went out before a failed delivery."""
    return int(_side(file, ".parts") or 0)


def mark_sent(file: Path, count: int) -> None:
    file.with_suffix(".parts").write_text(str(count))


def drop(file: Path) -> None:
    file.unlink()
    for suffix in SIDES:
        file.with_suffix(suffix).unlink(missing_ok=True)


def reply_of(file: Path) -> int | None:
    value = _side(file, ".reply")
    return int(value) if value.isdigit() else None
