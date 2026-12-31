import json
from pathlib import Path

from ghost import limits


def _snap(folder, name, pct, resets, at, home="/a"):
    body = {
        "_snapshot_at": at,
        "transcript_path": f"{home}/projects/x.jsonl",
        "rate_limits": {"five_hour": {"used_percentage": pct, "resets_at": resets}},
    }
    (folder / f"{name}.json").write_text(json.dumps(body))


def test_an_idle_session_does_not_hide_the_real_usage(tmp_path):
    _snap(tmp_path, "busy", 17, 5000, at=100)
    _snap(tmp_path, "idle", 1, 5001, at=200)
    _snap(tmp_path, "other", 80, 5000, at=300, home="/b")
    found = limits.read(tmp_path, now=1000, account=Path("/a"))
    assert found["five_hour"]["pct"] == 17


def test_a_new_window_starts_again(tmp_path):
    _snap(tmp_path, "old", 90, 5000, at=100)
    _snap(tmp_path, "new", 2, 23000, at=200)
    assert limits.read(tmp_path, now=1000)["five_hour"]["pct"] == 2
