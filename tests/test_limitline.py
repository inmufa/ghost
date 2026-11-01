import time

from ghost import limits
from ghost.bot import limitline


def _window(pct):
    return {"pct": pct, "resets_at": time.time() + 3600}


def test_footer_shows_five_hour_window_only(monkeypatch):
    monkeypatch.setattr(
        limits, "read", lambda: {"five_hour": _window(42), "seven_day": _window(43)}
    )
    text = limitline.footer()
    assert text.startswith("\n<b>5h 42%")
    assert "week" not in text


def test_footer_without_five_hour_window(monkeypatch):
    monkeypatch.setattr(limits, "read", lambda: {"seven_day": _window(43)})
    assert limitline.footer() == "\n<b>5h: no active window</b>"


def test_footer_without_any_data(monkeypatch):
    monkeypatch.setattr(limits, "read", dict)
    assert limitline.footer() == "\n<b>5h: no active window</b>"


def test_footer_adds_week_at_threshold_in_one_bold_run(monkeypatch):
    monkeypatch.setattr(
        limits, "read", lambda: {"five_hour": _window(42), "seven_day": _window(95)}
    )
    text = limitline.footer()
    assert text.count("<b>") == 1
    assert "5h 42%" in text
    assert "week 95%" in text
