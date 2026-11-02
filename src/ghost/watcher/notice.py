from ghost.locales import t

PREVIEW_CHARS = 80
MAX_LINES = 5


def _line(item: dict) -> str:
    sender = item.get("from") or item.get("title") or item["src"]
    text = item["text"][:PREVIEW_CHARS].replace("\n", " ")
    return t("seen.line", sender=sender, text=text)


def lines(items: list[dict]) -> str:
    """Who wrote what, for the head of a plan."""
    found = [_line(item) for item in items[:MAX_LINES]]
    if len(items) > MAX_LINES:
        found.append(t("seen.more", count=len(items) - MAX_LINES))
    return "\n".join(found)
