"""Read-only facts about a repo: its commit, and a branch that waits for a push."""

import subprocess
from pathlib import Path

PROTECTED = ("main", "master", "develop", "release")


def _git(repo: str, *args: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", "-C", repo, *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def head(repo: str) -> str:
    return _git(repo, "rev-parse", "HEAD")


def repos(folder: str) -> list[str]:
    """The folder itself, or the repos right inside it (backend/, frontend/...)."""
    root = Path(folder)
    if (root / ".git").exists():
        return [folder]
    return [str(g.parent) for g in sorted(root.glob("*/.git"))]


def unpushed(repo: str) -> str:
    """The current work branch when it has commits no remote has, else empty."""
    branch = _git(repo, "branch", "--show-current")
    if not branch or branch.split("/")[0] in PROTECTED or not _git(repo, "remote"):
        return ""
    ahead = _git(repo, "rev-list", "--count", "HEAD", "--not", "--remotes")
    return branch if ahead.isdigit() and int(ahead) else ""
