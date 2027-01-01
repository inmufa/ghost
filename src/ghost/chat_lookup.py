from ghost import keys
from ghost.paths import StatePaths

MAX_RESULTS = 15


def ask(paths: StatePaths, query: str) -> None:
    (paths.requests / f"{keys.new()}.txt").write_text(query.strip())


def take(paths: StatePaths) -> list[str]:
    queries = []
    for file in sorted(paths.requests.glob("*.txt")):
        queries.append(file.read_text())
        file.unlink()
    return queries


def match(
    dialogs: list[tuple[str, int, str]], query: str
) -> list[tuple[str, int, str]]:
    needle = query.lower()
    found = [dialog for dialog in dialogs if needle in dialog[0].lower()]
    return found[:MAX_RESULTS]
