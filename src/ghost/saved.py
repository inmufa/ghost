"""Saved sessions: one permanent Claude Code session per task, with its folder and topic."""

import difflib
import json
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from ghost import filelock
from ghost.paths import StatePaths
from ghost.projects import Project
from ghost.settings import ROOT

GENERAL = "general"
TEAM_SUFFIX = ".team"
KINDS = ("code", "research", "general")
TASKS_HOME = Path.home() / "tasks"
SLUG_LIMIT = 40
OVERLAP = 0.6
CLOSE = 0.75


@dataclass
class Saved:
    slug: str
    title: str
    kind: str
    repo: str
    created: float = 0.0
    topic: int = 0
    archived: bool = False
    renamed: bool = False


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:SLUG_LIMIT].strip("-")
    if not slug:
        msg = f"cannot make a task name from {text!r}; use Latin letters"
        raise ValueError(msg)
    return slug


def load(paths: StatePaths) -> dict[str, Saved]:
    try:
        raw = json.loads(paths.saved_file.read_text())
    except FileNotFoundError:
        return {}
    return {slug: Saved(**data) for slug, data in raw.items()}


@contextmanager
def editing(paths: StatePaths) -> Iterator[dict[str, Saved]]:
    with filelock.held(paths.saved_file):
        found = load(paths)
        yield found
        staging = paths.saved_file.with_suffix(".tmp")
        body = {slug: asdict(item) for slug, item in found.items()}
        staging.write_text(json.dumps(body, ensure_ascii=False, indent=1))
        staging.replace(paths.saved_file)


def get(paths: StatePaths, slot: str) -> Saved | None:
    return load(paths).get(slot.removesuffix(TEAM_SUFFIX))


def _words(slug: str, title: str) -> set[str]:
    words = set(slug.split("-"))
    if title.isascii():
        words |= set(slugify(title).split("-"))
    return words


def router() -> Saved:
    """The main chat, which only routes requests to tasks."""
    return Saved(GENERAL, "Main chat", "router", str(ROOT / "main"))


def similar(
    found: dict[str, Saved], slug: str, title: str, repo: str = ""
) -> list[Saved]:
    """Tasks that a new one would probably duplicate."""
    words = _words(slug, title)
    hits = []
    for item in found.values():
        other = _words(item.slug, item.title)
        overlap = len(words & other) / min(len(words), len(other))
        close = difflib.SequenceMatcher(None, slug, item.slug).ratio() > CLOSE
        if (repo and item.repo == repo) or overlap >= OVERLAP or close:
            hits.append(item)
    return hits


def create(  # noqa: PLR0913
    paths: StatePaths,
    slug: str,
    *,
    title: str = "",
    kind: str = "general",
    repo: str = "",
    separate: bool = False,
    make_folder: bool = False,
) -> Saved:
    slug = slugify(slug)
    if slug == GENERAL:
        msg = "'general' is the orchestrator itself"
        raise ValueError(msg)
    folder = Path(repo).expanduser().resolve() if repo else TASKS_HOME / slug
    if repo and not folder.is_dir() and not (make_folder and folder.parent.is_dir()):
        msg = f"folder does not exist: {folder}"
        raise ValueError(msg)
    title = title or slug.replace("-", " ").capitalize()
    with editing(paths) as found:
        if slug in found:
            msg = f"task '{slug}' already exists; send to it with: ghost run {slug}"
            raise ValueError(msg)
        close = similar(found, slug, title, str(folder) if repo else "")
        if close and not separate:
            names = ", ".join(f"{i.slug} ({i.title})" for i in close)
            msg = (
                f"this looks like the same work as: {names}. Reuse it with ghost run, "
                "or add --separate if it is really different"
            )
            raise ValueError(msg)
        folder.mkdir(parents=True, exist_ok=True)
        item = Saved(slug, title, kind, str(folder), created=time.time())
        found[slug] = item
    return item


def ensure(paths: StatePaths, project: Project) -> None:
    """A project from the projects file gets its session the first time it is used."""
    if project.name in load(paths):
        return
    with editing(paths) as found:
        found.setdefault(
            project.name,
            Saved(
                project.name, project.name, "code", project.repo, created=time.time()
            ),
        )


def update(paths: StatePaths, slug: str, **fields: object) -> None:
    with editing(paths) as found:
        for name, value in fields.items():
            setattr(found[slug], name, value)


def reopen(paths: StatePaths, slug: str | None) -> None:
    """A closed task that gets new work is open again, with a new topic."""
    item = get(paths, slug) if slug else None
    if item and item.archived:
        update(paths, item.slug, archived=False)


def by_topic(paths: StatePaths, topic: int | None) -> str:
    if not topic:
        return ""
    return next((i.slug for i in load(paths).values() if i.topic == topic), "")
