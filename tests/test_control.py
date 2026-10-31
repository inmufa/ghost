import json
import subprocess
import sys
import time

from ghost import control, runner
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


def test_interrupt_cancels_unfinished_and_combines_texts(paths):
    (paths.runs / "2.json").write_text(json.dumps({"text": "second"}))
    (paths.runs_active / "1.json").write_text(json.dumps({"text": "first"}))
    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    paths.active_file.write_text(
        json.dumps({"pid": sleeper.pid, "project": "kigo", "key": "1"})
    )
    earlier = control.interrupt(paths)
    assert earlier == ["first", "second"]
    sleeper.wait(timeout=5)
    assert (paths.runs_cancelled / "1.json").exists()
    assert (paths.runs_cancelled / "2.json").exists()
    assert not paths.active_file.exists()
    combined = control.combine(earlier, "third")
    for word in ("first", "second", "third"):
        assert word in combined


def test_interrupt_with_nothing_running_keeps_text(paths):
    assert control.interrupt(paths) == []
    assert control.combine([], "hello") == "hello"
