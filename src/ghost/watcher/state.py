import json
from dataclasses import dataclass, field

from ghost.paths import StatePaths


@dataclass
class WatcherState:
    last_id: dict[int, int] = field(default_factory=dict)
    issues: list[int] = field(default_factory=list)
    baselined: bool = False

    @classmethod
    def load(cls, paths: StatePaths) -> "WatcherState":
        if not paths.watcher_state.exists():
            return cls()
        raw = json.loads(paths.watcher_state.read_text())
        return cls(
            last_id={int(chat): int(mid) for chat, mid in raw["last_id"].items()},
            issues=list(raw["issues"]),
            baselined=bool(raw["baselined"]),
        )

    def save(self, paths: StatePaths) -> None:
        paths.watcher_state.write_text(
            json.dumps(
                {
                    "last_id": self.last_id,
                    "issues": self.issues,
                    "baselined": self.baselined,
                },
                indent=1,
            )
        )
