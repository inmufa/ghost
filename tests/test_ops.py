import json

from ghost import activity, doctor, runlog, tokens
from ghost.settings import Settings


def test_token_file_is_read_for_its_project_only(tmp_path):
    (tmp_path / "kigo.env").write_text("# note\nGITLAB_TOKEN='abc'\nX=1\n")
    assert tokens.read(tmp_path, "kigo") == {"GITLAB_TOKEN": "abc", "X": "1"}
    assert tokens.read(tmp_path, "lapka") == {}
    assert tokens.read(tmp_path, "../kigo") == {}


def test_worker_env_adds_project_tokens(tmp_path):
    (tmp_path / "kigo.env").write_text("ONLY_KIGO=1\n")
    assert tokens.worker_env(tmp_path, "kigo")["ONLY_KIGO"] == "1"
    assert "ONLY_KIGO" not in tokens.worker_env(tmp_path, "lapka")


def test_loose_token_files_are_reported(tmp_path):
    good, bad = tmp_path / "a.env", tmp_path / "b.env"
    good.write_text("A=1")
    bad.write_text("B=1")
    good.chmod(0o600)
    bad.chmod(0o644)
    assert tokens.loose_files(tmp_path) == ["b.env"]


def test_run_log_counts_team_runs_of_the_day(paths):
    runlog.record(paths, project="kigo", kind="team_batch", seconds=5, outcome="ok")
    runlog.record(paths, project="kigo", kind="owner", seconds=5, outcome="ok")
    assert runlog.team_runs_today(paths) == 1
    assert [e["kind"] for e in runlog.recent(paths, 5)] == ["team_batch", "owner"]


def test_doctor_flags_a_stale_heartbeat(paths):
    settings = Settings(STATE_DIR=paths.root)
    keys = {c.key: c.ok for c in doctor.run(settings, paths)}
    assert keys["heartbeat"] is False
    paths.heartbeat.touch()
    assert {c.key: c.ok for c in doctor.run(settings, paths)}["heartbeat"] is True


def test_usage_of_reads_result_event():
    line = json.dumps(
        {
            "type": "result",
            "result": "ok",
            "total_cost_usd": 0.5,
            "num_turns": 3,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        }
    )
    usage = activity.usage_of(line)
    assert usage["input_tokens"] == 10
    assert usage["cost"] == 0.5
    assert activity.usage_of('{"type": "assistant"}') is None
