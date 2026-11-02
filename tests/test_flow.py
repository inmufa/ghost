import json
import sys
import textwrap
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from ghost import (
    accounts,
    chat,
    control,
    followups,
    inbox,
    outbox,
    plans,
    runner,
    session,
    waitctl,
    waits,
    worker,
)
from ghost.bot import keyboards, supervise, waitloop
from ghost.bot.handlers import plans as plan_handlers
from ghost.bot.handlers.controls import show_queue

ITEM = {"src": "group", "from": "Anvar", "text": "deploy please"}

FAKE_CLAUDE = textwrap.dedent(
    """
    import json, sys, time
    for line in sys.stdin:
        text = json.loads(line)["message"]["content"]
        replay = {"type": "user", "isReplay": True, "message": {"content": text}}
        print(json.dumps(replay), flush=True)
        if text == "slow":
            tool = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "sleep"}}
            print(json.dumps({"type": "assistant", "message": {"content": [tool]}}), flush=True)
            time.sleep(1.5)
            result = {"type": "tool_result", "tool_use_id": "t1", "content": "ok"}
            print(json.dumps({"type": "user", "message": {"content": [result]}}), flush=True)
            time.sleep(3)
        usage = {"input_tokens": 1, "output_tokens": 2}
        event = {"type": "result", "result": "echo " + text, "session_id": "s1",
                 "usage": usage, "num_turns": 1}
        print(json.dumps(event), flush=True)
    """
)


def _fake(tmp_path):
    script = tmp_path / "fake_claude.py"
    script.write_text(FAKE_CLAUDE)
    return [sys.executable, str(script)]


def _run(paths, command, *, live=True):
    return session.run(
        command,
        prompt="hello",
        cwd=str(paths.root),
        env={},
        paths=paths,
        key="k1",
        project="kigo",
        live=live,
    )


def test_one_shot_run_returns_the_result_and_usage(paths, tmp_path):
    out = _run(paths, _fake(tmp_path), live=False)
    assert (out.text, out.session, out.error) == ("echo hello", "s1", False)
    assert out.usage["output_tokens"] == 2


def test_live_session_closes_and_hands_back_late_messages(paths, tmp_path):
    out = _run(paths, _fake(tmp_path))
    assert out.text == "echo hello"
    assert inbox.offer(paths, {"text": "late", "project": "kigo"}) == ""
    assert not paths.live_file.exists()


def test_message_fed_at_the_end_of_a_turn_gets_its_own_answer(paths, tmp_path):
    def offer_later():
        time.sleep(2.5)
        inbox.offer(paths, {"text": "more", "project": "kigo"})

    threading.Thread(target=offer_later).start()
    out = session.run(
        _fake(tmp_path),
        prompt="slow",
        cwd=str(paths.root),
        env={},
        paths=paths,
        key="k1",
        project="kigo",
        live=True,
    )
    assert out.text == "echo slow\n\necho more"
    assert not inbox.waiting(paths)


def test_offer_only_reaches_the_same_project(paths):
    inbox.open_live(paths, "k1", "kigo")
    assert inbox.offer(paths, {"text": "x", "project": "lapka"}) == ""
    assert inbox.offer(paths, {"text": "y", "project": None}) == "k1"
    assert inbox.offer(paths, {"text": "z", "project": "kigo"}) == "k1"
    assert [e["text"] for e in inbox.close_live(paths)] == ["y", "z"]


def test_interrupt_waits_for_the_running_command(paths, tmp_path):
    command = _fake(tmp_path)
    paths.interrupt_flag.touch()
    out = session.run(
        command,
        prompt="slow",
        cwd=str(paths.root),
        env={},
        paths=paths,
        key="k1",
        project="kigo",
        live=False,
    )
    assert out.interrupted
    assert not paths.interrupt_flag.exists()


def test_worker_hands_unfed_messages_back_to_the_stack(paths):
    inbox.open_live(paths, "k1", "kigo")
    inbox.offer(paths, {"text": "later", "project": "kigo"})
    worker.hand_back(paths)
    assert [e["text"] for e in control.peek_stack(paths)] == ["later"]


def test_limit_results_are_recognised():
    assert accounts.is_limit("Claude AI usage limit reached|1793539957", error=True)
    assert accounts.is_limit("You've hit your limit · resets 11pm", error=False)
    assert not accounts.is_limit(
        "Fixed the rate limit middleware in api.py " * 20, error=False
    )


def test_account_env_and_rotation(tmp_path):
    names = {"main": accounts.DEFAULT_DIR, "claude2": tmp_path / ".claude2"}
    assert accounts.env(names["main"]) == {}
    assert accounts.env(names["claude2"]) == {
        "CLAUDE_CONFIG_DIR": str(tmp_path / ".claude2")
    }
    assert accounts.next_of("main", names) == "claude2"
    assert accounts.next_of("claude2", names) == "main"


def test_limit_hit_is_parked_for_the_button(paths):
    claimed = paths.runs_active / "7.json"
    claimed.write_text(json.dumps({"text": "do x", "reply_to": 3}))
    worker.finish(
        paths, claimed, "kigo", "limit reached", outcome="limit", as_plan=False
    )
    assert json.loads((paths.limited / "7.json").read_text())["key"] == "7"
    assert not list(paths.outbox.glob("*.txt"))


def test_plain_owner_input_is_inlined_as_text(paths):
    run_file = paths.runs / "1.json"
    run_file.write_text(
        json.dumps({"source": "bot", "kind": "owner", "text": "hi {x}"})
    )
    assert worker._input_of(run_file) == "hi {x}"
    run_file.write_text(json.dumps({"kind": "team_batch", "items": [{"text": "a"}]}))
    assert '"items"' in worker._input_of(run_file)


def test_refs_cover_mrs_issues_tickets_and_links():
    text = "see !90 and #3, EXPERT-240, https://gitlab.com/x/-/merge_requests/91"
    assert followups.refs_of(text) == {"!90", "#3", "EXPERT-240", "!91", "#91"}
    assert followups.refs_of("price is 100# not a ref") == set()


def test_follow_ups_go_to_the_task_not_to_a_plan(paths):
    claimed = paths.runs_active / "8.json"
    claimed.write_text(json.dumps({"kind": "owner", "text": "finish #3"}))
    worker.finish(paths, claimed, "kigo", "Merged !90.", outcome="ok", as_plan=False)
    assert followups.watched_refs(paths) == {"#3", "!90"}
    items = [
        {"from": "Umar", "text": "!90 breaks login"},
        {"from": "Ali", "text": "hi"},
    ]
    assert followups.split(paths, items) == [items[1]]
    [(name, data)] = followups.unannounced(paths)
    assert data["key"] == "8"
    assert data["items"] == [items[0]]
    assert "!90 breaks login" in followups.continue_text(followups.take(paths, name))


async def test_queue_lists_stacked_messages(paths):
    control.stack(paths, {"text": "so you finished all the tasks?"})
    message = SimpleNamespace(answer=AsyncMock())
    await show_queue(message, paths)
    assert "finished all the tasks" in message.answer.call_args.args[0]


def _wait(paths, **extra):
    fields = {
        "project": "kigo",
        "check": "true",
        "say": "CI",
        "every": 60,
        "timeout": 600,
    }
    return waits.add(paths, **{**fields, **extra})


def test_wait_verdicts(paths):
    wait = _wait(paths, until="success", fail="failed")
    assert waits.verdict(wait, 0, "status: running", wait.next_at) == ""
    assert waits.verdict(wait, 0, "status: SUCCESS", wait.next_at) == "done"
    assert waits.verdict(wait, 0, "job failed", wait.next_at) == "failed"
    assert waits.verdict(wait, 0, "running", wait.deadline) == "timeout"
    plain = _wait(paths)
    assert waits.verdict(plain, 0, "", plain.next_at) == "done"
    assert waits.verdict(plain, 1, "", plain.next_at) == ""


async def test_finished_wait_reports_and_continues(paths, settings_for):
    _wait(paths, check="echo pipeline success", until="success", then="check health")
    await waitloop.tick(settings_for(paths), paths)
    assert waits.active(paths) == []
    assert "pipeline success" in next(paths.outbox.glob("*.txt")).read_text()
    [entry] = control.peek_stack(paths)
    assert "check health" in entry["text"]


def test_team_runs_cannot_register_waits(paths, monkeypatch, settings_for):
    monkeypatch.setenv("GHOST_RUN_KIND", "team_batch")
    monkeypatch.setattr(waitctl, "Settings", lambda: settings_for(paths))
    assert waitctl.main(["add", "--project", "k", "--check", "true", "--say", "x"]) == 1
    assert waits.active(paths) == []


def test_seed_carries_other_projects_recent_work(paths):
    chat.remember(
        paths,
        "general",
        session_id="g",
        account="main",
        tokens=1,
        ask="fix MR !87",
        answer="opened !91",
    )
    seed = chat.seed(paths, "kigo")
    assert "[general]" in seed
    assert "opened !91" in seed
    assert "general" in chat.threads(paths)
    assert "_recent" not in chat.threads(paths)


def test_personal_chat_plans_are_dropped_silently(paths):
    run_file = paths.runs_active / "1.json"
    run_file.write_text(json.dumps({"kind": "team_batch", "items": []}))
    worker.finish(paths, run_file, "kigo", "", outcome="skipped", as_plan=False)
    assert not outbox.waiting(paths)
    assert not list(paths.plans.glob("*.json"))


async def test_a_crashing_loop_is_reported_and_restarted(settings_for, paths):
    runs = []

    async def flaky():
        runs.append(1)
        if len(runs) == 1:
            msg = "boom"
            raise TypeError(msg)

    bot = SimpleNamespace(send_message=AsyncMock())
    supervise.RESTART_SECONDS = 0
    await supervise.supervise("demo", flaky, bot, settings_for(paths))
    assert len(runs) == 2
    assert "boom" in bot.send_message.call_args.args[1]


def test_plan_and_question_buttons_are_one_per_row():
    plan = keyboards.plan_keyboard("1")
    ask = keyboards.question_keyboard("1", ["a long option", "another long one"])
    assert [len(row) for row in plan.inline_keyboard] == [1, 1, 1]
    assert [len(row) for row in ask.inline_keyboard] == [1, 1]


async def test_chat_about_a_plan_starts_a_talk_and_keeps_the_plan(paths, monkeypatch):
    plans.save(paths, "1793000000000000000", "kigo", "do x", [ITEM])
    launched = []
    monkeypatch.setattr(
        runner,
        "launch",
        lambda p, payload, project: launched.append(payload) or Path("k"),
    )
    monkeypatch.setattr(plan_handlers, "track", lambda *a: None)
    message = SimpleNamespace(reply=AsyncMock())
    monkeypatch.setattr(plan_handlers, "Message", SimpleNamespace)
    query = SimpleNamespace(answer=AsyncMock(), message=message)
    cb = SimpleNamespace(key="1793000000000000000")
    await plan_handlers.discuss_plan(query, cb, None, paths)
    assert launched[0]["kind"] == "owner"
    assert "do x" in launched[0]["text"]
    assert plans.peek(paths, "1793000000000000000")
