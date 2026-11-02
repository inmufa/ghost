from ghost.watcher import hold
from ghost.watcher.notice import lines

ITEMS = [
    {"src": "group", "from": "Anvar", "text": "tz tashladim, yakshanba deploy"},
    {"src": "issue", "title": "Issue 7", "text": "x" * 300},
]


def test_lines_list_who_wrote_what():
    text = lines(ITEMS)
    assert "- Anvar: tz tashladim, yakshanba deploy" in text
    assert "- Issue 7: " + "x" * 80 in text
    assert "x" * 81 not in text


def test_lines_cap_the_preview_at_five():
    many = [{"src": "dm", "from": f"P{i}", "text": "hello there"} for i in range(8)]
    text = lines(many)
    assert "- and 3 more" in text
    assert "P5" not in text


def test_a_burst_waits_for_quiet_and_becomes_one_batch(paths):
    hold.add(paths, "kigo", ITEMS[:1], 0)
    hold.add(paths, "kigo", ITEMS[1:], 200)
    assert hold.ready(paths, 300) == {}
    assert hold.ready(paths, 200 + hold.QUIET_SECONDS) == {"kigo": ITEMS}
    assert hold.ready(paths, 10_000) == {}


def test_a_long_burst_is_released_after_the_max_hold(paths):
    for minute in range(0, 40, 5):
        hold.add(paths, "kigo", ITEMS[:1], minute * 60)
        released = hold.ready(paths, minute * 60)
        if released:
            break
    assert len(released["kigo"]) == hold.MAX_HOLD_SECONDS // 300 + 1
