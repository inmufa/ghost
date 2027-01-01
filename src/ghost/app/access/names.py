"""A short name for a device, from what its browser says about itself."""

SYSTEMS = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("Macintosh", "Mac"),
    ("Windows", "Windows"),
    ("Linux", "Linux"),
)
BROWSERS = (
    ("Edg", "Edge"),
    ("OPR/", "Opera"),
    ("YaBrowser", "Yandex"),
    ("Firefox", "Firefox"),
    ("FxiOS", "Firefox"),
    ("CriOS", "Chrome"),
    ("Chrome", "Chrome"),
    ("Safari", "Safari"),
)


def _first(agent: str, known: tuple[tuple[str, str], ...], other: str) -> str:
    return next((name for mark, name in known if mark in agent), other)


def of(agent: str, *, is_telegram: bool) -> str:
    app = "Telegram" if is_telegram else _first(agent, BROWSERS, "Browser")
    return f"{app} on {_first(agent, SYSTEMS, 'a computer')}"
