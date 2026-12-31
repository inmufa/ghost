import html
import re

ROW = re.compile(r"^\s*\|.*\|\s*$")
RULE = re.compile(r"^[\s|:-]+$")
HEADER_ROWS = 2
FENCE = re.compile(r"```[^\n`]*\n(.*?)\n?```", re.DOTALL)
HEADING = re.compile(r"^#{1,4}\s+(.+)$", re.MULTILINE)
BULLET = re.compile(r"^(\s*)[-*]\s+", re.MULTILINE)
LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)\"]+)\)")
BOLD = re.compile(r"\*\*(.+?)\*\*")
CODE = re.compile(r"`([^`\n]+)`")


def plain_tables(text: str) -> str:
    """Telegram has no tables: each row becomes a list line, without the header."""
    lines, rows = [], 0
    for line in text.split("\n"):
        if not ROW.match(line):
            rows = 0
            lines.append(line)
            continue
        rows += 1
        if RULE.match(line):
            if rows == HEADER_ROWS:
                lines.pop()
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        lines.append("- " + " · ".join(cell for cell in cells if cell))
    return "\n".join(lines)


def bold(match: re.Match) -> str:
    return f"<b>{match.group(1).replace('`', '')}</b>"


def _prose(escaped: str) -> str:
    escaped = HEADING.sub(r"<b>\1</b>", escaped)
    escaped = BULLET.sub(r"\1• ", escaped)
    escaped = BOLD.sub(bold, escaped)
    # Odd items are code: links inside code stay as written.
    pieces = CODE.split(escaped)
    return "".join(
        f"<code>{piece}</code>"
        if index % 2
        else LINK.sub(r'<a href="\2">\1</a>', piece)
        for index, piece in enumerate(pieces)
    )


def to_html(text: str) -> str:
    pieces = FENCE.split(html.escape(text, quote=False))
    return "".join(
        f"<pre>{piece}</pre>" if index % 2 else _prose(piece)
        for index, piece in enumerate(pieces)
    )


def esc(text: str) -> str:
    return html.escape(text, quote=False)
