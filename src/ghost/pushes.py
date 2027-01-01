"""Finished branches that wait for the owner's tap on Push."""

import json

from ghost import files, gitinfo
from ghost.paths import StatePaths

ENV = "GHOST_ALLOW_PUSH"
TEXT = (
    "The owner approved pushing {branches}. Push, then open or update the MR/PR and "
    "follow the project's delivery policy up to where it ends."
)


def refresh(paths: StatePaths, slug: str, folder: str) -> None:
    """Remember the task's unpushed branches, or forget them once they are pushed."""
    found = [
        {"repo": repo, "branch": branch, "head": gitinfo.head(repo)}
        for repo in gitinfo.repos(folder)
        if (branch := gitinfo.unpushed(repo))
    ]
    file = paths.pushes / f"{slug}.json"
    if found:
        files.write_json(file, found)
    else:
        file.unlink(missing_ok=True)


def waiting(paths: StatePaths, slug: str) -> list[dict]:
    try:
        return json.loads((paths.pushes / f"{slug}.json").read_text())
    except (OSError, ValueError):
        return []


def forget(paths: StatePaths, slug: str) -> None:
    """Not now: the branch stays as it is until the task changes something again."""
    (paths.pushes / f"{slug}.json").unlink(missing_ok=True)


def approve(paths: StatePaths, slug: str) -> dict | None:
    """The run payload for an approved push; None when a branch moved meanwhile."""
    found = waiting(paths, slug)
    (paths.pushes / f"{slug}.json").unlink(missing_ok=True)
    if not found or any(gitinfo.head(i["repo"]) != i["head"] for i in found):
        return None
    names = ", ".join(f"{i['branch']} in {i['repo']}" for i in found)
    return {
        "source": "bot",
        "kind": "owner",
        "text": TEXT.format(branches=names),
        "allow_push": True,
    }
