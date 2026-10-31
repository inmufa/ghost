import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from ghost import tokens
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import Settings

BINARIES = ("claude", "glab", "gh", "git")
HEARTBEAT_GRACE = 3


@dataclass(frozen=True)
class Check:
    key: str
    ok: bool = False
    detail: str = ""


def _private(path) -> bool:
    return path.exists() and not path.stat().st_mode & 0o077


def _projects(settings: Settings) -> list[Check]:
    try:
        projects = load_projects(settings.projects_file)
    except (OSError, ValueError, KeyError) as error:
        return [Check("projects_file", detail=str(error))]
    aliases = [a for p in projects.values() for a in p.aliases]
    clash = sorted({a for a in aliases if aliases.count(a) > 1})
    missing = [p.name for p in projects.values() if not Path(p.repo).is_dir()]
    return [
        Check("projects_file", ok=True, detail=f"{len(projects)} projects"),
        Check("alias_clashes", not clash, ", ".join(clash)),
        Check("repo_folders", not missing, ", ".join(missing)),
    ]


def _heartbeat(settings: Settings, paths: StatePaths) -> Check:
    if not paths.heartbeat.exists():
        return Check("heartbeat", detail="never seen")
    age = time.time() - paths.heartbeat.stat().st_mtime
    limit = HEARTBEAT_GRACE * 300
    return Check("heartbeat", age < limit, f"{round(age)}s ago")


def run(settings: Settings, paths: StatePaths) -> list[Check]:
    bot_env = settings.TOKENS_DIR.parent / "bot.env"
    loose = tokens.loose_files(settings.TOKENS_DIR)
    return [
        Check(
            "allowlist", bool(settings.ALLOWED_IDS), f"{len(settings.ALLOWED_IDS)} ids"
        ),
        Check("bot_token_mode", _private(bot_env)),
        Check("session_mode", _private(settings.TG_SESSION.with_suffix(".session"))),
        Check("token_modes", not loose, ", ".join(loose)),
        *_projects(settings),
        *(Check(f"binary.{b}", shutil.which(b) is not None) for b in BINARIES),
        _heartbeat(settings, paths),
    ]
