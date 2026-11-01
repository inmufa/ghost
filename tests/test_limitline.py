import time

from ghost import limits
from ghost.bot import limitline


def _window(pct):
    return {"pct": pct, "resets_at": time.time() + 3600}


def test_footer_shows_five_hour_window(monkeypatch):
    monkeypatch.setattr(limits, "read", lambda: {"five_hour": _window(42)})
    text = limitline.footer()
    assert text.startswith("\n\n<b>5h 42%")


def test_footer_falls_back_to_weekly(monkeypatch):
    monkeypatch.setattr(limits, "read", lambda: {"seven_day": _window(7)})
    assert "5h idle · week 7%" in limitline.footer()


def test_footer_without_any_data(monkeypatch):
    monkeypatch.setattr(limits, "read", dict)
    assert limitline.footer() == "\n\n<b>limits: no data</b>"


def test_footer_shows_both_windows_in_one_bold_run(monkeypatch):
    monkeypatch.setattr(
        limits, "read", lambda: {"five_hour": _window(42), "seven_day": _window(7)}
    )
    text = limitline.footer()
    assert text.count("<b>") == 1
    assert "5h 42%" in text
    assert "week 7%" in text
