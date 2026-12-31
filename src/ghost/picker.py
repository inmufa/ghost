"""The list of sessions in the terminal: arrows to move, type to filter, Enter to open."""

import curses
from dataclasses import dataclass

HINT = "arrows: move   type: search   Enter: open   Esc: quit"
CREATE = 'Enter: create "{name}" and open it'
TITLE_WIDTH = 34
STATE_WIDTH = 14
TOP = 3
ESCAPE = "\x1b"
ENTER = {"\n", "\r"}
ERASE = {"\x7f", "\b"}


@dataclass(frozen=True)
class Row:
    key: str
    title: str
    state: str = ""
    where: str = ""
    head: bool = False


def matching(rows: list[Row], text: str) -> list[Row]:
    """Rows whose title or folder has every typed word; headings go when searching."""
    words = text.lower().split()
    if not words:
        return rows
    return [
        r
        for r in rows
        if not r.head
        and all(w in f"{r.title} {r.key} {r.where}".lower() for w in words)
    ]


def move(rows: list[Row], at: int, step: int) -> int:
    """The next row that can be opened, staying put at the ends."""
    target = at + step
    while 0 <= target < len(rows) and rows[target].head:
        target += step
    return target if 0 <= target < len(rows) else at


def _line(row: Row) -> str:
    if row.head:
        return row.title
    title = row.title[:TITLE_WIDTH].ljust(TITLE_WIDTH)
    return f"  {title}  {row.state[:STATE_WIDTH].ljust(STATE_WIDTH)}  {row.where}"


def _draw(screen: curses.window, rows: list[Row], at: int, text: str) -> None:
    height, width = screen.getmaxyx()
    room = max(height - TOP - 1, 1)
    first = max(0, at - room + 1)
    screen.erase()
    screen.addnstr(0, 0, f"Ghost  {text}", width - 1, curses.A_BOLD)
    hint = HINT if rows or not text.strip() else CREATE.format(name=text.strip())
    screen.addnstr(1, 0, hint, width - 1, curses.A_DIM)
    for index, row in enumerate(rows[first : first + room], start=first):
        style = curses.A_DIM if row.head else curses.A_NORMAL
        if index == at:
            style = curses.A_REVERSE
        elif row.state == "running":
            style = curses.A_BOLD
        screen.addnstr(TOP + index - first, 0, _line(row), width - 1, style)
    screen.refresh()


def _loop(screen: curses.window, rows: list[Row]) -> tuple[str, str]:
    curses.curs_set(0)
    curses.use_default_colors()
    text, at = "", 0
    while True:
        shown = matching(rows, text)
        at = min(at, max(len(shown) - 1, 0))
        _draw(screen, shown, at, text)
        key = screen.get_wch()
        if key in {curses.KEY_UP, curses.KEY_DOWN}:
            at = move(shown, at, -1 if key == curses.KEY_UP else 1)
        elif key == ESCAPE:
            return "", ""
        elif key in ENTER or key == curses.KEY_ENTER:
            if shown:
                return shown[at].key, ""
            if text.strip():
                return "", text.strip()
        elif key in ERASE or key == curses.KEY_BACKSPACE:
            text, at = text[:-1], 0
        elif isinstance(key, str) and key.isprintable():
            text, at = text + key, 0


def pick(rows: list[Row]) -> tuple[str, str]:
    """(key of the chosen row, "") or ("", name for a new task); both empty on quit."""
    curses.set_escdelay(25)
    return curses.wrapper(_loop, rows)
