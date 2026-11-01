import json
import subprocess
import sys
import time

from ghost import control, models, outbox, runner
from ghost.bot.formatting import to_html


def test_pause_flag_round_trip(paths, monkeypatch):
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    assert control.is_paused(paths) is False
    control.pause(paths)
    assert control.is_paused(paths) is True
    (paths.runs / "1.json").write_text("{}")
    assert control.resume(paths) == 1
    assert control.is_paused(paths) is False


def test_stop_cancels_queue_and_kills_the_active_worker(paths):
    (paths.runs / "1.json").write_text("{}")
    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    paths.active_file.write_text(json.dumps({"pid": sleeper.pid, "project": "kigo"}))
    result = control.stop(paths)
    assert result == control.StopResult(killed=True, cancelled=1)
    deadline = time.time() + 5
    while sleeper.poll() is None and time.time() < deadline:
        time.sleep(0.05)
    assert sleeper.poll() is not None
    assert (paths.runs_cancelled / "1.json").exists()
    assert not paths.active_file.exists()


def test_stop_with_nothing_running_is_harmless(paths):
    assert control.stop(paths) == control.StopResult(killed=False, cancelled=0)


def test_report_formatting_escapes_html_and_keeps_light_markup():
    text = "# Done\n**merged** <b>x</b> see `MR !5`"
    assert to_html(text) == (
        "<b>Done</b>\n<b>merged</b> &lt;b&gt;x&lt;/b&gt; see <code>MR !5</code>"
    )


def test_stack_take_and_combine(paths):
    assert control.stack(paths, {"text": "a"}) == 1
    assert control.stack(paths, {"text": "b"}) == 2
    taken = control.take_stack(paths)
    assert [e["text"] for e in taken] == ["a", "b"]
    assert control.stacked(paths) == []
    combined = control.combine(["a", "b"])
    assert "a" in combined
    assert "b" in combined
    assert control.combine(["only"]) == "only"


def test_owner_busy_sees_queued_and_active_owner_runs(paths):
    assert control.owner_busy(paths) is False
    (paths.runs_active / "1.json").write_text(json.dumps({"kind": "question"}))
    assert control.owner_busy(paths) is False
    (paths.runs / "2.json").write_text(json.dumps({"text": "x"}))
    assert control.owner_busy(paths) is True


def test_interrupt_active_kills_owner_run(paths):
    (paths.runs_active / "1.json").write_text(json.dumps({"text": "first"}))
    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    paths.active_file.write_text(
        json.dumps({"pid": sleeper.pid, "project": "kigo", "key": "1"})
    )
    assert control.interrupt_active(paths) is True
    sleeper.wait(timeout=5)
    assert (paths.runs_cancelled / "1.json").exists()


def test_stop_clears_the_stack(paths):
    control.stack(paths, {"text": "a"})
    result = control.stop(paths)
    assert result.cancelled == 1
    assert control.stacked(paths) == []


def test_outbox_reply_sidecar(paths):
    outbox.put(paths, "report", reply_to=42)
    outbox.put(paths, "plain")
    files = sorted(paths.outbox.glob("*.txt"))
    assert [outbox.reply_of(f) for f in files] == [42, None]


def test_owner_busy_ignores_active_run_without_live_worker(paths):
    (paths.runs_active / "1.json").write_text(json.dumps({"kind": "owner"}))
    assert control.owner_busy(paths) is False


def test_model_choice_is_stored(paths):
    assert models.active(paths, "x") == "x"
    models.choose(paths, "opus")
    assert models.active(paths, "x") == "opus"


def test_claude_default_model_read_from_settings(tmp_path):
    file = tmp_path / "settings.json"
    file.write_text('{"model": "sonnet"}')
    assert models.claude_default(file) == "sonnet"
    assert models.claude_default(tmp_path / "none.json") == ""


def test_model_display_name_is_title_case():
    assert models.display("sonnet") == "Sonnet 5.5"
    assert models.display("claude-opus-5-5") == "Opus 5.5"
    assert models.display("default") == "default"


def test_stamp_prefixes_send_time():
    assert control.stamp("hi", None) == "hi"
    assert control.stamp("hi", 1_793_030_400).endswith("] hi")
