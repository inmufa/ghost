import time

from ghost import (
    digest,
    intent,
    intents,
    ledger,
    notes,
    pending,
    plans,
    questions,
    reminders,
    runner,
    slots,
)
from ghost.activity import of_event, result_of
from ghost.bot.progress import activity_of, orphaned, render
from ghost.watcher.approvals import target_of


def test_notes_digest_drops_done_first_and_keeps_owner_asks():
    text = "STABLE:\nrepo x\nOPEN:\nOWNER: ship it\nwork a\nDONE:\n" + "\n".join(
        f"- done {i} " + "z" * 30 for i in range(30)
    )
    out = notes.digest(text, 300)
    assert len(out) <= 300
    assert "OWNER: ship it" in out
    assert "repo x" in out


def test_ledger_tracks_status_and_merges_duplicates(paths):
    payload = {"kind": "team_batch", "items": [{"text": "fix it"}]}
    ledger.create(paths, "1", "kigo", payload)
    assert ledger.is_duplicate(paths, "kigo", payload)
    assert not ledger.is_duplicate(paths, "lapka", payload)
    ledger.set_status(paths, "1", "ok")
    assert ledger.get(paths, "1").status == "ok"
    assert ledger.get(paths, "../x") is None


def test_launch_records_a_task(paths, monkeypatch):
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    run_file = runner.launch(paths, {"text": "hello"}, None)
    assert ledger.get(paths, run_file.stem).project == "general"


def test_a_changed_plan_is_detected(paths):
    plans.save(paths, "7", "kigo", "1. do x", [], "abc")
    plan = plans.take(paths, "7", approved=True)
    assert plans.is_untouched(plan)
    assert not plans.is_untouched(
        plans.Plan("7", "kigo", "1. do y", [], "abc", plan.digest)
    )


def test_a_draft_edited_after_it_was_shown_is_not_sent(paths):
    (paths.pending / "K-1.txt").write_text("hello")
    pending.mark_announced(paths, "K-1", "hello")
    (paths.pending / "K-1.txt").write_text("hello and more")
    assert pending.approve(paths, "K-1") is False


def test_answering_a_question_closes_it(paths):
    body = '{"project": "kigo", "question": "Which?", "options": ["a", "b"]}'
    (paths.questions / "q1.json").write_text(body)
    assert [q.key for q in questions.unannounced(paths)] == ["q1"]
    question, choice = questions.answer(paths, "q1", 1)
    assert (question.project, choice) == ("kigo", "b")
    assert questions.answer(paths, "q1", 1) is None


def test_reminders_parse_and_fire(paths):
    now = time.time()
    due, what = reminders.parse("in 30m call Anvar", now)
    assert what == "call Anvar"
    assert round(due - now) == 1800
    assert reminders.parse("25:00 nope", now) is None
    reminders.add(paths, now - 1, "late")
    assert [r["text"] for r in reminders.pop_due(paths, now)] == ["late"]
    assert reminders.pop_due(paths, now) == []


def test_intents_respect_cooldown_limit_and_expiry(paths):
    intents.add(paths, "Deploy", "watch it", now=0)
    assert len(intents.fire(paths, "we DEPLOY now", now=10)) == 1
    assert intents.fire(paths, "deploy again", now=20) == []
    assert len(intents.fire(paths, "deploy later", now=4000)) == 1
    assert intents.fire(paths, "deploy", now=10**9) == []


def test_digest_is_silent_when_empty_and_sent_once_per_slot(paths):
    evening = 1_793_030_400
    assert digest.current_slot(evening) is not None
    assert digest.tick(paths, evening) is False
    ledger.create(paths, "1", "kigo", {"text": "do it"})
    ledger.set_status(paths, "1", "timeout")
    later = time.time() + 7 * 86400
    later = later - later % 86400 + 12 * 3600  # midday UTC: always inside a slot
    assert digest.current_slot(later) is not None
    assert digest.tick(paths, later) is True
    assert digest.tick(paths, later) is False


def test_reply_target_comes_from_the_draft_name():
    assert target_of("to_-1001234_fix", 5) == -1001234
    assert target_of("EXPERT-1", 5) == 5


def test_activity_defaults_to_thinking_then_follows_the_worker(paths):
    assert activity_of(paths, "k") == "thinking"
    (paths.activity / "k").write_text("searching the web: x")
    assert activity_of(paths, "k") == "searching the web: x"


def test_activity_labels_from_stream_events():
    def tool(name, **args):
        block = {"type": "tool_use", "name": name, "input": args}
        return {"type": "assistant", "message": {"content": [block]}}

    assert of_event(tool("WebSearch", query="aiogram")) == "searching the web: aiogram"
    assert of_event(tool("Bash", command="git pull")) == "pulling the repo"
    assert of_event(tool("Read", file_path="/a/b.py")) == "reading b.py"
    think = {"type": "assistant", "message": {"content": [{"type": "thinking"}]}}
    assert of_event(think) == "thinking"
    assert of_event({"type": "user"}) is None
    assert result_of('{"type": "result", "result": "hi"}') == "hi"
    assert result_of("garbage") is None


def test_orphaned_running_task_detected(paths, monkeypatch):
    sp = slots.scoped(paths, "kigo")
    monkeypatch.setattr(runner, "is_busy", lambda p: p.slot == "kigo")
    assert orphaned(paths, "k")
    sp.active_file.write_text('{"key": "k"}')
    assert not orphaned(paths, "k")
    sp.active_file.write_text('{"key": "other"}')
    assert orphaned(paths, "k")


def test_a_push_is_approved_only_by_the_owners_own_words():
    for text in ("push it", "ok merge MR 12", "deploy to dx", "open a PR"):
        assert intent.asks_push(text), text
    for text in (
        "fix the login bug",
        "don't push yet",
        "commit but do not merge",
        "add push notifications",
    ):
        assert not intent.asks_push(text), text


def test_progress_shows_the_newest_step():
    entries = [
        {"kind": "text", "text": "hello"},
        {"kind": "tool", "text": "running a command", "detail": "a < b"},
        {"kind": "text", "text": "the final answer"},
        {},
    ]
    shown = render(entries, 125)
    assert shown.startswith("hello\n▸ running a command · 2m\n<blockquote")
    assert "a &lt; b" in shown
    assert "final answer" not in shown
    assert render([], 0) == "thinking"
    assert render(entries[2:], 0) == "thinking"
