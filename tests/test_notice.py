from ghost import control, outbox, runner
from ghost.watcher.notice import spotted

ITEMS = [
    {"src": "group", "from": "Anvar", "text": "tz tashladim, yakshanba deploy"},
    {"src": "issue", "title": "Issue 7", "text": "x" * 300},
]


def written(paths):
    return outbox.waiting(paths)[0].read_text()


def test_notice_lists_who_wrote_what_and_says_it_is_starting(paths, monkeypatch):
    monkeypatch.setattr(runner, "is_busy", lambda _: False)
    spotted(paths, "kigo", ITEMS)
    text = written(paths)
    assert "**Spotted** in **kigo** (2):" in text
    assert "- Anvar: tz tashladim, yakshanba deploy" in text
    assert "- Issue 7: " + "x" * 80 in text
    assert "x" * 81 not in text
    assert text.endswith("Starting now.")


def test_notice_says_queued_when_a_worker_is_busy(paths, monkeypatch):
    monkeypatch.setattr(runner, "is_busy", lambda _: True)
    spotted(paths, "lapka", ITEMS[:1])
    assert written(paths).endswith("Queued behind the running task.")


def test_notice_says_held_when_paused(paths):
    control.pause(paths)
    spotted(paths, "kigo", ITEMS[:1])
    assert "Ghost is paused" in written(paths)


def test_notice_caps_the_preview_at_five_lines(paths, monkeypatch):
    monkeypatch.setattr(runner, "is_busy", lambda _: False)
    many = [{"src": "dm", "from": f"P{i}", "text": "hello there"} for i in range(8)]
    spotted(paths, "kigo", many)
    text = written(paths)
    assert "- and 3 more" in text
    assert "P5" not in text
