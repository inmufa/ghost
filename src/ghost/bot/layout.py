"""Long answers: the point stays visible, the rest folds into a tap-to-open quote."""

import re
from dataclasses import dataclass

from ghost import outbox
from ghost.bot.formatting import plain_tables, to_html

MARK = re.compile(r"^\W*details\W*$", re.IGNORECASE | re.MULTILINE)
SHORT = 500
HEAD = 350
OPEN, CLOSE = "<blockquote expandable>", "</blockquote>"


@dataclass(frozen=True)
class Part:
    """One Telegram message, with plain text for when the HTML is refused."""

    html: str
    plain: str


def _by_mark(text: str) -> tuple[str, str, str] | None:
    found = MARK.search(text)
    if not found or not text[: found.start()].strip():
        return None
    return text[: found.start()].strip(), text[found.end() :].strip(), ""


def _pieces(text: str) -> tuple[list[str], str]:
    """Paragraphs, or lines when the text is one block; and what joins them."""
    blocks = [b for b in text.split("\n\n") if b.strip()]
    if len(blocks) > 1:
        return blocks, "\n\n"
    return [line for line in text.splitlines() if line.strip()], "\n"


def split(text: str) -> tuple[str, str, str]:
    """(visible start, folded details, visible question at the end)."""
    text = text.strip()
    if marked := _by_mark(text):
        return marked
    if len(text) <= SHORT or "```" in text:
        return text, "", ""
    pieces, glue = _pieces(text)
    tail = [pieces.pop()] if len(pieces) > 1 and "?" in pieces[-1] else []
    head = [pieces.pop(0)]
    while pieces and len(glue.join([*head, pieces[0]])) <= HEAD:
        head.append(pieces.pop(0))
    return glue.join(head), glue.join(pieces), glue.join(tail)


def fold(text: str) -> str:
    return f"{OPEN}{to_html(text)}{CLOSE}" if text else ""


def parts(text: str) -> list[Part]:
    """The messages of one answer."""
    head, details, tail = split(text if "```" in text else plain_tables(text))
    folded = outbox.chunks(details) if details else []
    rows = [(to_html(piece), piece) for piece in outbox.chunks(head)]
    for index, piece in enumerate(folded):
        html, plain = rows[-1]
        if index == 0 and len(plain) + len(piece) <= outbox.CHUNK:
            rows[-1] = (f"{html}\n\n{fold(piece)}", f"{plain}\n\n{piece}")
        else:
            rows.append((fold(piece), piece))
    if tail:
        html, plain = rows[-1]
        if len(plain) + len(tail) <= outbox.CHUNK:
            rows[-1] = (f"{html}\n\n{to_html(tail)}", f"{plain}\n\n{tail}")
        else:
            rows += [(to_html(piece), piece) for piece in outbox.chunks(tail)]
    return [Part(html, plain) for html, plain in rows]
