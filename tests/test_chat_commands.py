import io
import json
import time
from types import SimpleNamespace

import pytest

from ghost import (
    claude_cmd,
    cli,
    decisions,
    files,
    followups,
    plans,
    reminders,
    runner,
    saved,
    talk,
    waits,
)

ITEM = {"src": "group", "from": "Anvar", "text": "deploy please"}
FORBIDDEN = ("web", "web-login", "tunnel", "install", "setup", "account", "venice")


@pytest.fixture
def launched(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    saved.create(paths, "trip", title="Trip")
    return lambda: [json.loads(one.read_text()) for one in _runs(paths)]


def _runs(paths):
    return sorted(paths.at("trip").runs.glob("*.json"))


@pytest.fixture
def ghost(paths, launched, settings_for, capsys):
    app = SimpleNamespace(paths=paths, settings=settings_for(paths), projects={})

    def run(*args: str) -> str:
        parsed = cli.parser().parse_args(args)
        parsed.func(app, parsed)
        return capsys.readouterr().out

    return run


def test_a_plan_is_read_and_then_run_without_a_push(paths, ghost, launched):
    plans.save(paths, "17", "trip", "move the date", [ITEM])
    assert "move the date" in ghost("plan", "17")
    assert launched() == []
    ghost("plan", "17", "run")
    assert launched()[0]["plan"] == "move the date"
    assert "allow_push" not in launched()[0]
    ghost("plan", "17", "run")
    assert len(launched()) == 1


def test_a_plan_changed_on_disk_does_not_run(paths, ghost, launched):
    plans.save(paths, "17", "trip", "move the date", [ITEM])
    file = paths.plans / "17.json"
    file.write_text(file.read_text().replace("move the date", "delete it all"))
    ghost("plan", "17", "run")
    assert launched() == []


def test_a_skipped_plan_is_gone(paths, ghost, launched):
    plans.save(paths, "17", "trip", "move the date", [ITEM])
    ghost("plan", "17", "skip")
    assert plans.waiting(paths) == []
    assert launched() == []


@pytest.mark.parametrize(("action", "runs"), [("continue", 1), ("ignore", 0)])
def test_a_follow_up_is_settled_once(paths, ghost, launched, action, runs):
    followups.park(paths, {"key": "1", "project": "trip", "ask": "date"}, [ITEM])
    name = followups.waiting(paths)[0][0]
    assert "deploy please" in ghost("followup", name)
    ghost("followup", name, action)
    ghost("followup", name, action)
    assert len(launched()) == runs
    assert followups.waiting(paths) == []


def test_an_answer_goes_to_the_task_and_into_its_chat(
    paths, ghost, launched, monkeypatch
):
    body = {"project": "trip", "question": "Which flat?", "options": ["A", "B"]}
    files.write_json(paths.questions / "trip-flat.json", body)
    monkeypatch.setattr("sys.stdin", io.StringIO("The first one\n"))
    ghost("answer", "trip-flat")
    assert "The first one" in launched()[0]["text"]
    assert [row["text"] for row in talk.last(paths, "trip", 2)] == [
        "Which flat?",
        "The first one",
    ]
    assert decisions.answer(paths, "trip-flat", "B").run is None


def test_reminders_are_added_listed_and_forgotten(paths, ghost):
    ghost("remind", "in", "2h", "call", "Bob")
    assert "call Bob" in ghost("remind")
    assert "no such" in ghost("remind", "--forget", "2")
    ghost("remind", "--forget", "1")
    assert reminders.waiting(paths) == []
    with pytest.raises(ValueError, match="say when"):
        ghost("remind", "call", "Bob")


def test_a_wait_is_listed_and_cancelled(paths, ghost, monkeypatch):
    wait = SimpleNamespace(
        id="7", project="trip", say="the answer", tries=2, deadline=time.time()
    )
    monkeypatch.setattr(waits, "active", lambda _: [wait])
    assert "the answer" in ghost("waits")
    assert "cancelled" not in ghost("waits", "--cancel", "nothing")


def test_the_main_chat_gets_named_commands_only(tmp_path):
    flags = claude_cmd.router_flags([tmp_path / "attachments"])
    allowed = flags[flags.index("--allowedTools") + 1].split(",")
    assert "Bash(ghost run:*)" in allowed
    assert f"Read(/{tmp_path}/attachments/**)" in allowed
    assert not any(f"Bash(ghost {name}:*)" in allowed for name in FORBIDDEN)
    assert all(rule.startswith(("Bash(ghost ", "Read(//")) for rule in allowed)
    assert flags[flags.index("--permission-mode") + 1] == "dontAsk"
    known = cli.parser()._subparsers._group_actions[0].choices
    assert set(claude_cmd.ROUTER_COMMANDS) <= set(known)
