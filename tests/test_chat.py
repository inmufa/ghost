from ghost import activity, chat, worker


def test_thread_is_kept_per_project_and_dropped(paths):
    chat.remember(paths, "kigo", "s1")
    chat.remember(paths, "kigo", "s2")
    chat.remember(paths, "lapka", "x")
    assert chat.session(paths, "kigo") == "s2"
    assert chat.drop(paths, "kigo") == 2
    assert chat.session(paths, "kigo") == ""
    assert chat.session(paths, "lapka") == "x"
    assert chat.drop_all(paths) == 1
    assert chat.session(paths, "lapka") == ""


def test_long_thread_is_dropped_by_itself(paths):
    for _ in range(chat.MAX_RUNS):
        chat.remember(paths, "kigo", "s")
    assert chat.session(paths, "kigo") == ""


def test_session_id_is_read_from_result_event():
    line = '{"type":"result","session_id":"abc","result":"hi"}'
    assert activity.session_of(line) == "abc"
    assert activity.session_of('{"type":"assistant"}') == ""
    assert activity.session_of("garbage") == ""


def test_resume_uses_the_short_template():
    assert worker.template_for("owner", resume=True) == "resume.md"
    assert worker.template_for("owner") == "prompt.md"


def test_run_file_is_shown_as_the_task():
    event = {"name": "Read", "input": {"file_path": "/x/runs/1793524227016751942.json"}}
    other = {"name": "Read", "input": {"file_path": "/x/app.py"}}
    assert activity.label_for(event["name"], event["input"]) == "reading task"
    assert activity.label_for(other["name"], other["input"]) == "reading app.py"
