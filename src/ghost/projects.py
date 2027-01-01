import json
import re
from dataclasses import dataclass
from pathlib import Path

KEY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")


@dataclass(frozen=True)
class Project:
    name: str
    repo: str
    policy: str
    groups: frozenset[int]
    dms: frozenset[int]
    approver: int | None
    aliases: frozenset[str]
    health_url: str = ""
    orders: tuple[dict, ...] = ()
    reply_tier: str = "draft"


def load_projects(path: Path) -> dict[str, Project]:
    raw = json.loads(path.read_text())
    return {
        name: Project(
            name=name,
            repo=str(Path(data["repo"]).expanduser()),
            policy=data["policy"],
            groups=frozenset(int(chat) for chat in data.get("groups", {})),
            dms=frozenset(int(chat) for chat in data.get("dms", {})),
            approver=data.get("approver"),
            aliases=frozenset({name, *data.get("aliases", [])}),
            health_url=data.get("health_url", ""),
            orders=tuple(data.get("orders", [])),
            reply_tier=data.get("reply_tier", "draft"),
        )
        for name, data in raw.items()
        if isinstance(data, dict) and "policy" in data
    }


class ProjectRegistry:
    """Re-reads the projects file when it changes, so edits apply without a restart."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._mtime = 0.0
        self._projects: dict[str, Project] = {}

    def get(self) -> dict[str, Project]:
        mtime = self._path.stat().st_mtime
        if mtime != self._mtime:
            try:
                self._projects = load_projects(self._path)
            except (json.JSONDecodeError, KeyError):
                return self._projects
            self._mtime = mtime
        return self._projects


def chat_projects(projects: dict[str, Project]) -> dict[int, str]:
    return {
        chat: project.name
        for project in projects.values()
        for chat in (*project.groups, *project.dms)
    }


def all_aliases(projects: dict[str, Project]) -> list[str]:
    return sorted({alias for project in projects.values() for alias in project.aliases})


def route(text: str, projects: dict[str, Project]) -> tuple[str | None, str]:
    head, _, rest = text.strip().partition(" ")
    key = head.lower().strip(":,-")
    owners = {
        alias.lower(): project.name
        for project in projects.values()
        for alias in project.aliases
    }
    if key in owners and rest.strip():
        return owners[key], rest.strip()
    return None, text.strip()


def chat_names(path: Path) -> dict[int, tuple[str, str]]:
    """{chat: (its name, its project)} as written in the projects file."""
    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return {
        int(chat): (str(name), project)
        for project, data in raw.items()
        if isinstance(data, dict)
        for group in ("groups", "dms")
        for chat, name in (data.get(group) or {}).items()
    }
