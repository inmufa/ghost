import json
from dataclasses import dataclass
from pathlib import Path

ALIASES = {
    "kigo": "kigo",
    "lapka": "lapka",
    "expert": "e-expert",
    "e-expert": "e-expert",
    "eexpert": "e-expert",
    "veshalka": "veshalka-uzb",
}


@dataclass(frozen=True)
class Project:
    name: str
    repo: str
    policy: str
    groups: frozenset[int]
    dms: frozenset[int]
    approver: int | None


def load_projects(path: Path) -> dict[str, Project]:
    raw = json.loads(path.read_text())
    return {
        name: Project(
            name=name,
            repo=data["repo"],
            policy=data["policy"],
            groups=frozenset(int(chat) for chat in data.get("groups", {})),
            dms=frozenset(int(chat) for chat in data.get("dms", {})),
            approver=data.get("approver"),
        )
        for name, data in raw.items()
        if isinstance(data, dict) and "policy" in data
    }


def chat_projects(projects: dict[str, Project]) -> dict[int, str]:
    return {
        chat: project.name
        for project in projects.values()
        for chat in (*project.groups, *project.dms)
    }


def route(text: str) -> tuple[str | None, str]:
    head, _, rest = text.strip().partition(" ")
    key = head.lower().strip(":,-")
    if key in ALIASES and rest.strip():
        return ALIASES[key], rest.strip()
    return None, text.strip()
