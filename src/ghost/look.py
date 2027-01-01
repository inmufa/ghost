"""Read-only looks into the project folders, for the main chat.

It can see what the owner works on, and never a secret: the file names in `private` are
refused and what looks like a secret value is covered in everything that is printed.
"""

import re
import subprocess
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

from ghost import gitinfo, private, saved
from ghost.paths import StatePaths

ROOTS = ("projects", "unicon")
COMMIT = re.compile(r"[0-9a-f]{6,40}")
GIT_TIMEOUT = 15
MAX_REPOS, MAX_COMMITS, MAX_CHANGED, MAX_FOUND = 6, 8, 15, 60
MAX_LINES, MAX_LINE, MAX_OUTPUT = 300, 300, 14_000
LOG = "%h %cd %s"
WHEN = "--date=format-local:%d.%m %H:%M"
SAFE = ("-c", "core.fsmonitor=false", "-c", "core.quotepath=false")
PLAIN = ("--no-ext-diff", "--no-textconv", "--no-color")


class LookError(ValueError):
    pass


@dataclass(frozen=True)
class Folder:
    path: Path
    repos: list[str]


def _roots() -> list[Path]:
    return [(Path.home() / name).resolve() for name in ROOTS]


def _candidates(paths: StatePaths, name: str) -> list[Path]:
    item = saved.get(paths, name)
    own = [Path(item.repo).resolve()] if item and item.slug == name else []
    if own and own[0] not in _roots():
        return own
    inside = [root / name for root in _roots()] if name else []
    return [Path(name).expanduser(), *inside, *own]


def _is_allowed(paths: StatePaths, path: Path) -> bool:
    repos = [Path(item.repo).resolve() for item in saved.load(paths).values()]
    homes = [repo for repo in repos if not Path.home().resolve().is_relative_to(repo)]
    inside = any(path.is_relative_to(home) for home in [*_roots(), *homes])
    return inside and not private.is_private(path)


def folder(paths: StatePaths, name: str) -> Folder:
    for candidate in _candidates(paths, name):
        path = candidate.resolve()
        if candidate.is_absolute() and path.is_dir() and _is_allowed(paths, path):
            return Folder(path, gitinfo.repos(str(path)))
    msg = f"no project folder '{name}'. Give a task name or a folder in ~/projects"
    raise LookError(msg)


def _git(repo: str | Path, *args: str) -> str:
    try:
        done = subprocess.run(  # noqa: S603
            ["git", *SAFE, "-C", str(repo), *args],  # noqa: S607
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            timeout=GIT_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        msg = "that took too long, ask for something smaller"
        raise LookError(msg) from None
    return done.stdout.rstrip()


def _shown(text: str) -> str:
    lines = [line[:MAX_LINE] for line in private.cover(text).splitlines()]
    whole = "\n".join(lines)
    if len(whole) <= MAX_OUTPUT:
        return whole
    return whole[:MAX_OUTPUT] + "\n… there is more, ask for something smaller"


def _first(text: str, count: int) -> str:
    lines = text.splitlines()
    more = [f"… and {len(lines) - count} more"] if len(lines) > count else []
    return "\n".join([*lines[:count], *more])


def _repo(repo: str) -> str:
    changed = _first(_git(repo, "status", "--short"), MAX_CHANGED)
    log = _git(repo, "log", f"-{MAX_COMMITS}", f"--format={LOG}", WHEN)
    unpushed = len(gitinfo.subjects(repo, 1000))
    branch = _git(repo, "branch", "--show-current") or "(none)"
    return "\n".join(
        [
            f"{repo}: branch {branch}, {unpushed} commits not pushed",
            f"changed and not committed:\n{changed}" if changed else "all committed",
            f"last commits:\n{log}",
        ]
    )


def overview(where: Folder) -> str:
    names = sorted(one.name for one in where.path.iterdir() if one.name[0] != ".")
    parts = [f"{where.path} holds: {', '.join(names[:MAX_FOUND])}"]
    parts += [_repo(repo) for repo in where.repos[:MAX_REPOS]]
    if left := where.repos[MAX_REPOS:]:
        parts.append(f"more repos, look at them by name: {', '.join(left)}")
    return _shown("\n\n".join(parts))


def commit(where: Folder, sha: str) -> str:
    if not COMMIT.fullmatch(sha):
        msg = "a commit is 6 to 40 letters and digits"
        raise LookError(msg)
    args = ("show", *PLAIN, "--stat", "--patch", sha, "--", ".", *private.excludes())
    found = next((text for repo in where.repos if (text := _git(repo, *args))), "")
    return _shown(found) or "no such commit here"


def changes(where: Folder) -> str:
    args = ("diff", *PLAIN, "--stat", "--patch", "HEAD", "--", ".")
    found = [_git(repo, *args, *private.excludes()) for repo in where.repos]
    return _shown("\n".join(filter(None, found))) or "nothing changed since the commit"


def _searches(where: Folder) -> list[tuple[Path, str]]:
    repos = [(Path(repo), "--untracked") for repo in where.repos[:MAX_REPOS]]
    return repos or [(where.path, "--no-index")]


def find(where: Folder, words: str) -> str:
    found = []
    for place, kind in _searches(where):
        args = ("grep", kind, "-n", "-I", "-i", "-F", "-e", words, "--", ".")
        text = _git(place, *args, *private.excludes())
        found += [f"{place.name}/{line}" for line in text.splitlines()]
    return _shown(_first("\n".join(found), MAX_FOUND)) or "not found"


def _names(where: Folder) -> list[str]:
    if not where.repos:
        files = (one for one in where.path.rglob("*") if one.is_file())
        return [str(one.relative_to(where.path)) for one in islice(files, 2000)]
    listing = ("ls-files", "--cached", "--others", "--exclude-standard")
    return [
        str(Path(repo, name).relative_to(where.path))
        for repo in where.repos
        for name in _git(repo, *listing).splitlines()
    ]


def files(where: Folder, word: str) -> str:
    found = [name for name in _names(where) if word.lower() in name.lower()]
    return _shown(_first("\n".join(found), MAX_FOUND)) or "no such files"


def _may_show(where: Folder, name: str, file: Path) -> bool:
    """What git is told to leave out is often a secret, and never the work itself."""
    if not file.is_relative_to(where.path) or not file.is_file():
        return False
    if private.is_private(file) or private.is_private(Path(name)):
        return False
    return not _git(file.parent, "check-ignore", str(file))


def show(where: Folder, name: str, start: int) -> str:
    file = (where.path / name).resolve()
    if not _may_show(where, name, file):
        msg = "no such file, or it is private and cannot be shown"
        raise LookError(msg)
    try:
        lines = private.cover(file.read_text()).splitlines()
    except (OSError, UnicodeDecodeError):
        msg = f"cannot read '{name}' as text"
        raise LookError(msg) from None
    first = max(start, 1)
    rows = lines[first - 1 : first - 1 + MAX_LINES]
    body = "\n".join(f"{number}  {line}" for number, line in enumerate(rows, first))
    return _shown(
        f"{name}, lines {first}-{first + len(rows) - 1} of {len(lines)}\n{body}"
    )
