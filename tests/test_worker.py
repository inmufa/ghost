import json
import subprocess
import sys
import textwrap

import pytest

from ghost import (
    chat,
    keys,
    ledger,
    offers,
    outbox,
    prompts,
    pushes,
    refusals,
    runner,
    saved,
    session,
    worker,
)
from ghost.settings import Settings

FAKE = textwrap.dedent(
    """\
    #!{python}
    import json, os, pathlib, sys
    args = sys.argv[1:]
    if args[:1] == ["agents"]:
        print(os.environ.get("FAKE_AGENTS", "[]"))
        sys.exit()
    text = json.loads(sys.stdin.readline())["message"]["content"]
    resumed = "--resume" in args
    sid = args[args.index("--resume" if resumed else "--session-id") + 1]
    home = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"])
    with (home / "calls.jsonl").open("a") as log:
        log.write(json.dumps({{"args": args, "text": text, "cwd": os.getcwd(),
                              "push": os.environ.get("GHOST_ALLOW_PUSH", "")}}) + "\\n")
    folder = home / "projects" / "x"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{{sid}}.jsonl").touch()
    failed = "break" in text
    print(json.dumps({{"type": "result", "result": "boom" if failed else "done",
                      "is_error": failed, "session_id": sid, "usage": {{}},
                      "permission_denials": json.loads(os.environ.get("FAKE_DENIED", "[]"))}}))
    """
)


@pytest.fixture
def ghost(paths, tmp_path, monkeypatch):
    """A worker environment whose claude is a script that records its calls."""
    binary = tmp_path / "claude"
    binary.write_text(FAKE.format(python=sys.executable))
    binary.chmod(0o755)
    home = tmp_path / "account"
    home.mkdir()
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(worker.accounts, "active_usage", lambda *_: {})
    settings = Settings(
        STATE_DIR=paths.root,
        TOKENS_DIR=tmp_path / "tokens",
        CLAUDE_BIN=str(binary),
        ACCOUNTS={"main": home},
        _env_file=None,
    )
    monkeypatch.setattr(worker, "Settings", lambda: settings)
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)

    def send(task, **payload):
        run_file = runner.launch(paths, {"kind": "owner", **payload}, task)
        worker.run(run_file)
        calls = home / "calls.jsonl"
        rows = calls.read_text().splitlines() if calls.exists() else []
        status = ledger.get(paths, run_file.stem).status
        return status, [json.loads(row) for row in rows]

    return send


def _after(args, flag):
    return args[args.index(flag) + 1]


def test_every_request_resumes_the_same_session(paths, ghost):
    saved.create(paths, "flat", kind="research")
    status, _ = ghost("flat", text="find a flat")
    assert status == "ok"
    _, [first, second] = ghost("flat", text="only with a balcony")
    session = chat.session(paths, "flat", "main")
    assert _after(first["args"], "--session-id") == session
    assert _after(second["args"], "--resume") == session
    assert second["text"] == "only with a balcony"
    rules = [_after(c["args"], "--append-system-prompt") for c in (first, second)]
    assert rules[0] == rules[1]
    assert "research" in rules[0]
    assert first["cwd"].endswith("tasks/flat")
    assert [outbox.slot_of(f) for f in outbox.waiting(paths)] == ["flat", "flat"]


def test_a_failed_request_is_reported_and_keeps_the_session(paths, ghost):
    saved.create(paths, "flat")
    ghost("flat", text="start")
    before = chat.session(paths, "flat", "main")
    status, calls = ghost("flat", text="break")
    assert status == "failed"
    assert len(calls) == 2
    assert chat.session(paths, "flat", "main") == before
    assert "boom" in outbox.waiting(paths)[-1].read_text()


def test_a_session_open_in_a_window_is_left_alone(paths, ghost, monkeypatch):
    saved.create(paths, "flat")
    ghost("flat", text="start")
    window = [{"sessionId": chat.session(paths, "flat", "main"), "pid": 1}]
    monkeypatch.setenv("FAKE_AGENTS", json.dumps(window))
    status, calls = ghost("flat", text="more")
    assert status == "failed"
    assert len(calls) == 1
    assert "open" in outbox.waiting(paths)[-1].read_text()


def test_the_main_chat_only_routes(paths, ghost):
    _, [call] = ghost(None, text="find me a flat")
    assert call["cwd"].endswith("/main")
    assert _after(call["args"], "--tools") == "Bash,Read"
    assert _after(call["args"], "--permission-mode") == "dontAsk"
    assert _after(call["args"], "--setting-sources") == "project"
    assert "--append-system-prompt" not in call["args"]


def test_an_unknown_task_is_reported(ghost):
    status, calls = ghost("nope", text="x")
    assert (status, calls) == ("crashed", [])


def test_a_new_session_starts_from_the_digest(paths, ghost):
    saved.create(paths, "flat")
    ghost("flat", text="two rooms")
    chat.bind(paths, "flat", "main", chat.new_id())
    _, calls = ghost("flat", text="go on")
    assert "two rooms" in calls[-1]["text"]
    assert prompts.SEED_HEAD in calls[-1]["text"]


def _git(folder, *args):
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", "-C", str(folder), *who, *args], check=True)


def test_push_is_blocked_until_the_owner_taps(paths, ghost, tmp_path):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "feat/cart")
    _git(repo, "remote", "add", "origin", "https://example.com/x.git")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "one")
    saved.create(paths, "shop", kind="code", repo=str(repo))
    _, [call] = ghost("shop", text="add a cart")
    assert "Bash(git push *)" in _after(call["args"], "--disallowedTools")
    assert call["push"] == ""
    assert [i["branch"] for i in pushes.waiting(paths, "shop")] == ["feat/cart"]

    payload = pushes.approve(paths, "shop")
    _, calls = ghost("shop", **payload)
    assert "git push" not in _after(calls[-1]["args"], "--disallowedTools")
    assert calls[-1]["push"] == "1"
    assert prompts.PUSH_NOTE in calls[-1]["text"]


def test_a_branch_that_moved_needs_a_new_approval(paths, tmp_path):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "feat/cart")
    _git(repo, "remote", "add", "origin", "https://example.com/x.git")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "one")
    pushes.refresh(paths, "shop", str(repo))
    _git(repo, "commit", "-q", "--allow-empty", "-m", "two")
    assert pushes.approve(paths, "shop") is None


def test_every_kind_of_rules_renders(paths, tmp_path):
    settings = Settings(STATE_DIR=paths.root, _env_file=None)
    project = worker.load_projects(settings.projects_file)["kigo"]
    for kind in saved.KINDS:
        item = saved.Saved("kigo", "Kigo", kind, str(tmp_path))
        text = prompts.rules(settings, paths, item, project)
        assert text.startswith("You are Ghost")
        assert project.policy in text
    run_file = tmp_path / "1.json"
    run_file.write_text('{"kind": "team_batch", "items": [{"text": "a {b}"}]}')
    assert "PLAN ONLY" in prompts.plan(paths, run_file, item, project)


def test_a_notice_with_plain_text_does_not_break_the_run():
    notice = '{"type": "system", "message": "Permission denied"}'
    assert "message" not in session._event(notice)
    assert session._event("garbage") == {}


def test_keys_of_two_processes_differ(monkeypatch):
    monkeypatch.setattr(keys.time, "time_ns", lambda: 1_000_000_000_123_456_000)
    monkeypatch.setattr(keys.os, "getpid", lambda: 41_001)
    first = keys.new()
    monkeypatch.setattr(keys.os, "getpid", lambda: 41_002)
    assert first < keys.new()


def test_the_gate_stands_before_the_tools_of_a_task_only(paths, ghost):
    saved.create(paths, "flat")
    _, calls = ghost("flat", text="go")
    settings = json.loads(_after(calls[-1]["args"], "--settings"))
    assert "ghost.sharing.gate" in json.dumps(settings["hooks"]["PreToolUse"])
    _, calls = ghost(None, text="hello")
    assert "--settings" not in calls[-1]["args"]


def test_the_approval_lasts_one_run(paths, ghost, monkeypatch):
    saved.create(paths, "flat")
    denied = {"tool_name": "Bash", "tool_input": {"command": "rm a, b"}}
    monkeypatch.setenv("FAKE_DENIED", json.dumps([denied]))
    ghost("flat", text="clean up")
    [item] = offers.unannounced(paths.refused)
    payload = refusals.approve(paths, "flat", item["key"])
    monkeypatch.setenv("FAKE_DENIED", "[]")
    _, calls = ghost("flat", **payload)
    allowed = json.loads(_after(calls[-1]["args"], "--settings"))
    assert allowed["permissions"] == {"allow": ["Bash(rm a, b)"]}
    assert calls[-1]["text"].endswith("rm a, b")
    _, calls = ghost("flat", text="more")
    assert "permissions" not in json.loads(_after(calls[-1]["args"], "--settings"))
    assert not offers.unannounced(paths.refused)


def test_only_the_main_chat_hears_what_goes_on(paths, ghost, monkeypatch):
    monkeypatch.setattr(worker.briefing, "text", lambda *_: "NEWS")
    saved.create(paths, "trip")
    _, calls = ghost("trip", text="hi")
    assert "NEWS" not in calls[-1]["text"]
    _, calls = ghost("general", text="what's pending?")
    assert calls[-1]["text"].startswith("NEWS")
    assert calls[-1]["text"].endswith("what's pending?")


def test_the_main_chat_answers_when_the_news_cannot_be_read(paths, ghost, monkeypatch):
    def broken(*_):
        msg = "bad file"
        raise ValueError(msg)

    monkeypatch.setattr(worker.briefing, "text", broken)
    status, calls = ghost("general", text="what's pending?")
    assert status == "ok"
    assert "what's pending?" in calls[-1]["text"]
