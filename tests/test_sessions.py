import fcntl
import json
from types import SimpleNamespace

from ghost import control, runner, slots
from ghost.bot import sessions
from ghost.bot.stack import resolve


def _queue(paths, name, project, kind="owner"):
    body = {"kind": kind, "project": project, "text": "x"}
    (paths.runs / f"{name}.json").write_text(json.dumps(body))


def test_each_project_has_its_own_worker_lock(paths):
    kigo = slots.scoped(paths, "kigo")
    lapka = slots.scoped(paths, "lapka")
    with kigo.worker_lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert runner.is_busy(kigo)
        assert not runner.is_busy(lapka)


def test_team_plans_never_block_the_owner_session():
    assert slots.name_of("kigo", "team_batch") == "kigo.team"
    assert slots.name_of("kigo") == "kigo"
    assert slots.name_of(None) == slots.GENERAL
    assert slots.project_of("kigo.team") == "kigo"
    assert slots.project_of(slots.GENERAL) is None


def test_stopping_one_session_leaves_the_others_queued(paths):
    _queue(paths, "1", "kigo")
    _queue(paths, "2", "lapka")
    result = sessions.stop(paths, "kigo")
    assert result.cancelled == 1
    assert [f.stem for f in control.queued_runs(paths)] == ["2"]


def _message(reply_id=None):
    original = SimpleNamespace(message_id=reply_id) if reply_id else None
    return SimpleNamespace(reply_to_message=original)


def test_routing_prefers_name_then_reply_then_current(paths):
    slots.link(paths, 50, "lapka")
    slots.choose(paths, "e-expert")
    assert resolve(paths, _message(50), "kigo") == "kigo"
    assert resolve(paths, _message(50), None) == "lapka"
    assert resolve(paths, _message(), None) == "e-expert"
    assert resolve(paths, _message(99), None) == "e-expert"


def test_without_a_current_session_messages_go_to_general(paths):
    assert resolve(paths, _message(), None) == slots.GENERAL


def test_overview_lists_projects_and_skips_team_sessions(paths):
    slots.scoped(paths, "kigo.team")
    found = sessions.overview(paths, {"kigo": None, "lapka": None})
    assert [f["slot"] for f in found] == ["general", "kigo", "lapka"]
    assert {f["state"] for f in found} == {"idle"}
