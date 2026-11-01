import html
import re

HEADING = re.compile(r"^#{1,4}\s+(.+)$", re.MULTILINE)
BOLD = re.compile(r"\*\*(.+?)\*\*")
CODE = re.compile(r"`([^`\n]+)`")


def bold(match: re.Match) -> str:
    return f"<b>{match.group(1).replace('`', '')}</b>"


def to_html(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = HEADING.sub(r"<b>\1</b>", escaped)
    escaped = BOLD.sub(bold, escaped)
    return CODE.sub(r"<code>\1</code>", escaped)


def esc(text: str) -> str:
    return html.escape(text, quote=False)
