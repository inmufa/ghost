import asyncio
import json
import subprocess
from dataclasses import dataclass

from ghost.watcher.state import WatcherState

LIMIT = 1500


@dataclass(frozen=True)
class WatchConfig:
    poll_seconds: int
    gitlab_project: str
    issue_project: str
    triggers: tuple[str, ...]
    daily_team_cap: int = 12

    @classmethod
    def load(cls, raw: dict) -> "WatchConfig":
        return cls(
            poll_seconds=raw["poll_seconds"],
            gitlab_project=raw["gitlab_project"],
            issue_project=raw["issue_project"],
            triggers=tuple(raw["triggers"]),
            daily_team_cap=raw.get("daily_team_cap", 12),
        )


def _list_issues(project: str) -> list[dict] | None:
    result = subprocess.run(
        ["glab", "issue", "list", "-R", project, "--output", "json"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    try:
        return json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return None


async def new_issues(watch: WatchConfig, state: WatcherState) -> list[dict]:
    issues = await asyncio.to_thread(_list_issues, watch.gitlab_project)
    if issues is None:
        return []
    seen = set(state.issues)
    fresh = [issue for issue in issues if issue["iid"] not in seen]
    state.issues = sorted(seen | {issue["iid"] for issue in issues})
    if not state.baselined:
        state.baselined = True
        return []
    return [
        {
            "src": "issue",
            "iid": issue["iid"],
            "title": issue["title"],
            "text": (issue.get("description") or "")[:LIMIT],
        }
        for issue in fresh
    ]
