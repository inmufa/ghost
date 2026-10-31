SECTIONS = ("STABLE", "OPEN", "DONE")
OWNER_MARK = "OWNER:"
DROP_ORDER = ("DONE", "STABLE", "OPEN")


def _tagged(text: str) -> list[tuple[str, str]]:
    section, rows = "STABLE", []
    for line in text.splitlines():
        head = line.strip().rstrip(":").upper()
        if head in SECTIONS:
            section = head
        rows.append((section, line))
    return rows


def _size(rows: list[tuple[str, str]]) -> int:
    return sum(len(line) + 1 for _, line in rows)


def digest(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    rows = _tagged(text)
    for section in DROP_ORDER:
        for index in range(len(rows)):
            if _size(rows) <= limit:
                break
            kind, line = rows[index]
            droppable = kind == section and OWNER_MARK not in line
            if droppable and line.strip().upper().rstrip(":") not in SECTIONS:
                rows[index] = (kind, "")
    kept = "\n".join(line for _, line in rows if line.strip())
    return kept[:limit]
