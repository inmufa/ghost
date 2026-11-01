import time

from ghost import limits, models
from ghost.bot import limitline


def _window(pct):
    return {"pct": pct, "resets_at": time.time() + 3600}


def _footer(monkeypatch, found):
    monkeypatch.setattr(limitline, "_context", lambda paths: "")
    monkeypatch.setattr(limits, "current", lambda *_a: found)
    monkeypatch.setattr(models, "active", lambda paths, fallback="": "opus")
    return limitline.footer()


def test_footer_always_shows_week_without_reset_time(monkeypatch):
    text = _footer(monkeypatch, {"five_hour": _window(42), "seven_day": _window(43)})
    assert text == "\n\n<b>Opus 5.5 · 5h 42% · w 43%</b>"


def test_five_hour_reset_shown_from_70(monkeypatch):
    text = _footer(monkeypatch, {"five_hour": _window(70), "seven_day": _window(43)})
    assert text.count("resets") == 1
    assert text.index("resets") < text.index("w ")


def test_week_reset_shown_from_95(monkeypatch):
    text = _footer(monkeypatch, {"five_hour": _window(10), "seven_day": _window(95)})
    assert text.count("resets") == 1
    assert text.index("resets") > text.index("w ")


def test_missing_five_hour_counts_as_zero(monkeypatch):
    text = _footer(monkeypatch, {"seven_day": _window(43)})
    assert text == "\n\n<b>Opus 5.5 · 5h 0% · w 43%</b>"


def test_no_data(monkeypatch):
    assert _footer(monkeypatch, {}) == "\n\n<b>Opus 5.5 · 5h 0%</b>"


def test_footer_starts_with_blank_line_and_model(monkeypatch):
    text = _footer(monkeypatch, {"five_hour": _window(42), "seven_day": _window(43)})
    assert text.startswith("\n\n<b>")
    assert "Opus 5.5 · 5h 42%" in text


def test_context_percentage_from_ctx_file(tmp_path):
    paths = limitline.StatePaths(tmp_path)
    paths.ctx_file.write_text('{"tokens": 50000, "window": 200000}')
    assert limitline._context(paths) == "ctx 25%"
    paths.ctx_file.write_text('{"tokens": 50000}')
    assert limitline._context(paths) == "ctx 25%"
    paths.ctx_file.unlink()
    assert limitline._context(paths) == ""


def test_footer_lists_context_last(monkeypatch):
    monkeypatch.setattr(limits, "current", lambda *_a: {"seven_day": _window(43)})
    monkeypatch.setattr(models, "active", lambda paths, fallback="": "opus")
    monkeypatch.setattr(limitline, "_context", lambda paths: "ctx 25%")
    assert limitline.footer() == "\n\n<b>Opus 5.5 · 5h 0% · w 43% · ctx 25%</b>"
