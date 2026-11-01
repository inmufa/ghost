import time

from ghost import limits
from ghost.bot import limitline


def _window(pct):
    return {"pct": pct, "resets_at": time.time() + 3600}


def test_footer_shows_five_hour_window(monkeypatch):
    monkeypatch.setattr(limits, "read", lambda: {"five_hour": _window(42)})
    text = limitline.footer()
    assert text.startswith("\n\n<b>5h limit: 42% used")


def test_footer_falls_back_to_weekly(monkeypatch):
    monkeypatch.setattr(limits, "read", lambda: {"seven_day": _window(7)})
    assert "no active window, weekly 7% used" in limitline.footer()


def test_footer_without_any_data(monkeypatch):
    monkeypatch.setattr(limits, "read", dict)
    assert limitline.footer() == "\n\n<b>5h limit: no active window</b>"
