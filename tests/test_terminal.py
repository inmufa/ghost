import pytest

from ghost import cli, pushes, runner, saved, service


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    return saved.create(paths, "flat")


@pytest.fixture
def terminal(paths, settings_for, monkeypatch):
    launched = []
    monkeypatch.setattr(cli, "Settings", lambda: settings_for(paths))
    monkeypatch.setattr(runner, "spawn_worker", launched.append)
    monkeypatch.delenv("GHOST_RUN_KIND", raising=False)
    monkeypatch.delenv(pushes.ENV, raising=False)

    def call(*words):
        args = cli.parser().parse_args(words)
        return args.func(cli.App(), args)

    call.launched = launched
    return call


def test_terminal_creates_and_runs_a_task(paths, flat, terminal, capsys):
    terminal("new", "tickets", "--kind", "research")
    terminal("run", "tickets", "find", "cheap", "ones", "--level", "hard")
    assert '"level": "hard"' in terminal.launched[0].read_text()
    terminal("run", "expert", "status")
    assert '"project": "e-expert"' in terminal.launched[1].read_text()
    with pytest.raises(ValueError, match="no task"):
        terminal("run", "unknown", "x")
    assert "started: tickets" in capsys.readouterr().out


def test_a_session_cannot_approve_its_own_push(flat, terminal, monkeypatch):
    monkeypatch.setenv("GHOST_RUN_KIND", "owner")
    with pytest.raises(ValueError, match="did not ask"):
        terminal("run", "flat", "push", "--allow-push")
    monkeypatch.setenv(pushes.ENV, "1")
    terminal("run", "flat", "push", "--allow-push")
    assert '"allow_push": true' in terminal.launched[0].read_text()


def test_the_mac_agent_restarts_the_bot_and_spares_running_tasks(tmp_path):
    agent = service.agent("/venv/python", tmp_path / "bot.log")
    assert agent["ProgramArguments"] == ["/venv/python", "-m", "ghost.bot"]
    assert agent["KeepAlive"]
    assert agent["AbandonProcessGroup"]
