from ghost import activity, chat


def test_session_id_is_read_from_result_event():
    line = '{"type":"result","session_id":"abc","result":"hi"}'
    assert activity.session_of(line) == "abc"
    assert activity.session_of('{"type":"assistant"}') == ""
    assert activity.session_of("garbage") == ""


def test_run_file_is_shown_as_the_task():
    event = {"name": "Read", "input": {"file_path": "/x/runs/1793524227016751942.json"}}
    other = {"name": "Read", "input": {"file_path": "/x/app.py"}}
    assert activity.label_for(event["name"], event["input"]) == "reading task"
    assert activity.label_for(other["name"], other["input"]) == "reading app.py"


def _say(paths, task, ask="q", level=""):
    chat.remember(paths, task, tokens=1000, ask=ask, answer="a", level=level)


def test_a_task_keeps_one_session_per_account(paths):
    first = chat.begin(paths, "kigo", "main")
    _say(paths, "kigo")
    _say(paths, "kigo")
    assert chat.session(paths, "kigo", "main") == first
    assert chat.session(paths, "kigo", "claude2") == ""
    second = chat.begin(paths, "kigo", "claude2")
    assert chat.session_ids(paths) == {first, second}
    assert chat.drop(paths, "kigo") == 2
    assert chat.session(paths, "kigo", "main") == ""


def test_seed_keeps_recent_exchanges_only(paths):
    for index in range(chat.KEEP_EXCHANGES + 2):
        _say(paths, "kigo", ask=f"ask{index}")
    seed = chat.seed(paths, "kigo")
    assert "ask0" not in seed
    assert f"ask{chat.KEEP_EXCHANGES + 1}" in seed


def test_a_light_request_does_not_change_the_level_of_the_task(paths):
    _say(paths, "kigo", level="hard")
    _say(paths, "kigo", level="light")
    assert chat.entry(paths, "kigo")["level"] == "hard"
