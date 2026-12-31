from ghost import activity, chat, session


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


def test_entries_keep_text_and_commands_in_order():
    event = {
        "type": "assistant",
        "message": {
            "content": [
                {"type": "text", "text": " Checking git. "},
                {
                    "type": "tool_use",
                    "name": "Bash",
                    "input": {"command": "git status"},
                },
                {
                    "type": "tool_use",
                    "name": "Read",
                    "input": {"file_path": "/x/app.py"},
                },
            ]
        },
    }
    got = activity.entries_of(event)
    assert [e["kind"] for e in got] == ["text", "tool", "tool"]
    assert got[0]["text"] == "Checking git."
    assert got[1] == {
        "kind": "tool",
        "text": "checking git history",
        "detail": "git status",
    }
    assert got[2]["text"] == "reading app.py"
    assert activity.entries_of({"type": "user"}) == []


def test_stream_log_roundtrip_and_render(paths):
    from ghost.bot import progress  # noqa: PLC0415

    file = paths.activity / "k"
    session._log(
        file,
        {
            "type": "assistant",
            "message": {"content": [{"type": "text", "text": "a <b>"}]},
        },
    )
    session._log(
        file,
        {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}
                ]
            },
        },
    )
    got = progress.read_log(paths, "k", 0)
    assert len(got) == 2
    assert progress.read_log(paths, "k", 2) == []
    assert progress.render(got[0]) == "a &lt;b&gt;"
    assert progress.render(got[1]).startswith("▸ ")


def test_run_file_paths_never_reach_chat():
    event = {
        "type": "assistant",
        "message": {
            "content": [
                {"type": "text", "text": "see /a/runs/active/123.json now"},
                {
                    "type": "tool_use",
                    "name": "Bash",
                    "input": {"command": "cat /a/runs/active/123.json"},
                },
            ]
        },
    }
    found = activity.entries_of(event)
    assert found[0]["text"] == "see the task now"
    assert found[1]["detail"] == "cat the task"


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
