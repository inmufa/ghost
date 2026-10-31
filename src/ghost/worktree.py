import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def _git(repo: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603
        ["git", "-C", repo, *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )


@contextmanager
def checkout(repo: str, folder: Path, *, enabled: bool) -> Iterator[str]:
    if not enabled or _git(repo, "rev-parse", "--git-dir").returncode != 0:
        yield repo
        return
    added = _git(repo, "worktree", "add", "--detach", str(folder), "HEAD")
    if added.returncode != 0:
        yield repo
        return
    try:
        yield str(folder)
    finally:
        _git(repo, "worktree", "remove", "--force", str(folder))


def head(repo: str) -> str:
    result = _git(repo, "rev-parse", "HEAD")
    return result.stdout.strip() if result.returncode == 0 else ""
