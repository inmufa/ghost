import fcntl
import json

from ghost import control, runner, slots
from ghost.bot import sessions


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
