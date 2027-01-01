"""Carry Ghost's state and chats to another computer, where the folders differ.

The same two steps run in both directions: `pack` on the computer that served,
`unpack` on the one that serves next.
"""

import argparse
import json
import re
import shutil
import time
from pathlib import Path

from ghost import chat, saved
from ghost.paths import StatePaths
from ghost.settings import get_settings

# Belongs to one computer: signed-in devices, who holds what right now, caches, logs.
STAYS = ("app", "line", "live", "activity", "bot_name")
NOT_CARRIED = ("*.lock", "*.log", "*.tmp", "mcp-*.json", "active.json", "live.json")
AS_WRITTEN = ("talk",)


class Mapping:
    """Where each folder of one computer is on the other; the longest prefix wins."""

    def __init__(self, pairs: dict[str, str]) -> None:
        self.pairs = pairs
        found = "|".join(re.escape(old) for old in sorted(pairs, key=len, reverse=True))
        # A whole folder name only: /home/a does not match /home/ab.
        self._found = re.compile(f"(?:{found})(?![A-Za-z0-9_-])")

    def text(self, value: str) -> str:
        return self._found.sub(lambda hit: self.pairs[hit[0]], value)

    def tree(self, value: object) -> object:
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.tree(item) for item in value]
        if isinstance(value, dict):
            return {self.text(key): self.tree(item) for key, item in value.items()}
        return value


def folder_of(cwd: str) -> str:
    """The folder under `projects/` where Claude Code keeps a directory's chats."""
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def _rewrite(file: Path, mapping: Mapping) -> None:
    try:
        body = json.loads(file.read_text())
    except (UnicodeDecodeError, ValueError):
        return
    file.write_text(json.dumps(mapping.tree(body), ensure_ascii=False, indent=1))


def pack_state(state: Path, out: Path, mapping: Mapping) -> None:
    def skipped(folder: str, names: list[str]) -> list[str]:
        found = [n for n in names if any(Path(n).match(p) for p in NOT_CARRIED)]
        return found + [n for n in STAYS if Path(folder) == state and n in names]

    shutil.copytree(state, out, ignore=skipped)
    for file in out.rglob("*.json"):
        if file.relative_to(out).parts[0] not in AS_WRITTEN:
            _rewrite(file, mapping)


def _moved_chat(source: Path, target: Path, mapping: Mapping) -> None:
    """A copy whose recorded working folders are the other computer's."""
    cwd = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
    target.parent.mkdir(parents=True, exist_ok=True)
    with (
        source.open(errors="surrogateescape") as old,
        target.open("w", errors="surrogateescape") as new,
    ):
        for line in old:
            new.write(cwd.sub(lambda hit: mapping.text(hit[0]), line))


def pack_chats(
    paths: StatePaths, config_dir: Path, out: Path, account: str, mapping: Mapping
) -> list[str]:
    """Every task's chat on this account, with its notes; returns the tasks taken."""
    folders = {slug: item.repo for slug, item in saved.load(paths).items()}
    folders[saved.GENERAL] = saved.router().repo
    projects = config_dir.expanduser() / "projects"
    taken = []
    for slot, kept in chat.threads(paths).items():
        session = kept["sessions"].get(account)
        repo = folders.get(slot.removesuffix(saved.TEAM_SUFFIX))
        source = next(projects.glob(f"*/{session}.jsonl"), None) if session else None
        if not source or not repo:
            continue
        target = out / folder_of(mapping.text(repo))
        _moved_chat(source, target / source.name, mapping)
        for name in (session, "memory"):
            if (source.parent / name).is_dir():
                shutil.copytree(source.parent / name, target / name, dirs_exist_ok=True)
        taken.append(slot)
    return taken


def pack(
    paths: StatePaths, config_dir: Path, out: Path, account: str, mapping: Mapping
) -> list[str]:
    pack_state(paths.root, out / "state", mapping)
    return pack_chats(paths, config_dir, out / "projects", account, mapping)


def unpack(packed: Path, state: Path, config_dir: Path) -> Path:
    """Put a packed copy in place; what was here is kept and returned."""
    backup = state.with_name(f"{state.name}.before-{time.strftime('%Y%m%d-%H%M%S')}")
    new = state.with_name(f"{state.name}.new")
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(packed / "state", new)
    for name in STAYS:
        here = state / name
        if here.is_dir():
            shutil.copytree(here, new / name, dirs_exist_ok=True)
        elif here.exists():
            shutil.copy2(here, new / name)
    if state.exists():
        state.rename(backup)
    new.rename(state)
    projects = config_dir.expanduser() / "projects"
    for file in (packed / "projects").rglob("*"):
        if file.is_dir():
            continue
        target = projects / file.relative_to(packed / "projects")
        if target.exists():
            kept = backup / "replaced-chats" / file.relative_to(packed / "projects")
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, kept)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target)
    return backup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["pack", "unpack"])
    parser.add_argument("folder", type=Path, help="the packed copy")
    parser.add_argument("--account", required=True)
    parser.add_argument("--map", action="append", default=[], metavar="OLD=NEW")
    args = parser.parse_args()
    settings = get_settings()
    paths = StatePaths(settings.STATE_DIR)
    config_dir = settings.ACCOUNTS[args.account]
    if args.step == "unpack":
        print(unpack(args.folder, paths.root, config_dir))  # noqa: T201
        return
    mapping = Mapping(dict(pair.split("=", 1) for pair in args.map))
    print(*pack(paths, config_dir, args.folder, args.account, mapping))  # noqa: T201


if __name__ == "__main__":
    main()
