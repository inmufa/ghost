"""Turn an existing Claude Code session into a saved task."""

from pathlib import Path

from ghost import chat, gitinfo, saved, transcripts
from ghost.paths import StatePaths


def _free_slug(paths: StatePaths, title: str, session: str) -> str:
    try:
        slug = saved.slugify(title)
    except ValueError:
        slug = f"session-{session[:8]}"
    taken = {*saved.load(paths), saved.GENERAL}
    return f"{slug[:30]}-{session[:8]}" if slug in taken else slug


def _waiting_task(paths: StatePaths, slug: str, folder: str) -> saved.Saved | None:
    """The named task, or the only task of this folder, if it has no session yet."""
    tasks = saved.load(paths)
    if slug:
        fits = [tasks[slug]] if slug in tasks else []
    else:
        fits = [i for i in tasks.values() if i.repo == folder]
    if len(fits) != 1 or fits[0].slug in chat.threads(paths):
        return None
    return fits[0]


def adopt(
    paths: StatePaths,
    config_dir: Path,
    account: str,
    session: str,
    *,
    slug: str = "",
    title: str = "",
) -> saved.Saved:
    file = transcripts.find(config_dir, session)
    if file is None:
        msg = f"this account has no session {session}"
        raise ValueError(msg)
    if session in chat.session_ids(paths):
        msg = "this session already belongs to a task"
        raise ValueError(msg)
    found = transcripts.read(file)
    if item := _waiting_task(paths, slug, found.cwd):
        chat.bind(paths, item.slug, account, session)
        saved.reopen(paths, item.slug)
        return item
    title = title or found.title or slug or session[:8]
    item = saved.create(
        paths,
        slug or _free_slug(paths, title, session),
        title=title,
        kind="code" if gitinfo.repos(found.cwd) else "general",
        repo=found.cwd,
        separate=True,
    )
    chat.bind(paths, item.slug, account, session)
    return item
