"""Close a finished task: its topic goes away, its session stays."""

from ghost import control, runner, saved, slots
from ghost.paths import StatePaths


def close(paths: StatePaths, slug: str) -> saved.Saved:
    item = saved.get(paths, slug)
    if item is None:
        msg = f"no task '{slug}'"
        raise ValueError(msg)
    scoped = slots.scoped(paths, item.slug)
    if runner.is_busy(scoped) or control.queued_runs(scoped) or control.stacked(scoped):
        msg = f"{item.title} still has work; wait for it or stop it first"
        raise ValueError(msg)
    saved.update(paths, item.slug, archived=True)
    return item
