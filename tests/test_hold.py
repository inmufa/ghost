import json
import time

import pytest

from ghost import hold, runner, worker


@pytest.fixture
def spawned(monkeypatch):
    found = []
    monkeypatch.setattr(runner, "spawn_worker", found.append)
    return found


def _team(paths, text, project="kigo"):
    payload = {"kind": "team_batch", "items": [{"text": text}]}
    return runner.launch(paths, payload, project)


def _until(paths, moment):
    body = {"account": "main", "until": moment}
    paths.hold_file.write_text(json.dumps(body))


def test_the_hold_lasts_until_the_full_window_resets(paths):
    reset = time.time() + 900
    usage = {
        "five_hour": {"pct": 100, "resets_at": reset},
        "seven_day": {"pct": 40, "resets_at": reset + 9000},
    }
    assert hold.start(paths, "main", usage) == reset
    assert hold.is_on(paths, "main")
    assert not hold.is_on(paths, "claude2")


def test_team_runs_wait_and_owner_runs_do_not(paths, spawned):
    _until(paths, time.time() + 900)
    team = _team(paths, "a")
    owner = runner.launch(paths, {"kind": "owner", "text": "b"}, "kigo")
    assert worker.claim(paths, team, "main") is None
    assert team.exists()
    assert worker.claim(paths, owner, "main")


def test_after_the_reset_waiting_messages_go_together(paths, spawned):
    _until(paths, time.time() + 900)
    first, second = _team(paths, "a"), _team(paths, "b")
    other = _team(paths, "c", "lapka")
    spawned.clear()
    hold.release(paths, "main")
    assert spawned == []
    _until(paths, time.time() - 1)
    hold.release(paths, "main")
    assert spawned == [first, other]
    assert not second.exists()
    items = json.loads(first.read_text())["items"]
    assert [i["text"] for i in items] == ["a", "b"]
    hold.release(paths, "main")
    assert len(spawned) == 2
