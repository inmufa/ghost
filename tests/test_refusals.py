import pytest

from ghost import offers, refusals, runner, saved


def _bash(command):
    return {
        "tool_name": "Bash",
        "tool_use_id": command,
        "tool_input": {"command": command},
    }


@pytest.fixture
def refused(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    saved.create(paths, "flat")
    refusals.keep(paths, "flat", [_bash("rm <old>.txt")])
    return offers.unannounced(paths.refused)[0]["key"]


def test_an_old_button_does_not_approve_a_newer_step(paths, refused):
    refusals.keep(paths, "flat", [_bash("rm other.txt")])
    assert refusals.approve(paths, "flat", refused) is None


def test_pushes_and_steps_too_long_to_show_are_not_offered():
    found = refusals.steps(
        [_bash("git -C x push"), _bash("x" * 3000), _bash("ls"), _bash("ls")]
    )
    assert [step["text"] for step in found] == ["ls"]


def test_a_wildcard_never_becomes_a_rule():
    assert refusals.rules(["rm *.log", "ls"]) == ["Bash(ls)"]
