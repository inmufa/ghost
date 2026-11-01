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
    worker._log_entries(file, [{"kind": "text", "text": "a <b>"}])
    worker._log_entries(
        file, [{"kind": "tool", "text": "running a command", "detail": "ls"}]
    )
    got = progress.read_log(paths, "k", 0)
    assert len(got) == 2
    assert progress.read_log(paths, "k", 2) == []
    assert progress.render(got[0]) == "a &lt;b&gt;"
    assert progress.render(got[1]) == "▸ running a command\n<code>ls</code>"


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


def test_compact_replaces_thread_with_summary(paths):
    chat.remember(paths, "kigo", "s1")
    assert chat.threads(paths) == {"kigo": 1}
    chat.compacted(paths, "kigo", "sum")
    assert chat.session(paths, "kigo") == ""
    assert chat.summary(paths, "kigo") == "sum"
    chat.remember(paths, "kigo", "s2")
    assert chat.summary(paths, "kigo") == ""
