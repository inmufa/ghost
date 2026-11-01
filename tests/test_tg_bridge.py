import json

from ghost import tg_bridge


def test_a_request_is_taken_once_and_answered(paths):
    paths.tg_requests.mkdir(parents=True, exist_ok=True)
    paths.tg_replies.mkdir(parents=True, exist_ok=True)
    (paths.tg_requests / "a.json").write_text(json.dumps({"op": "chats"}))
    assert tg_bridge.take(paths) == [("a", {"op": "chats"})]
    assert tg_bridge.take(paths) == []
    tg_bridge.reply(paths, "a", {"chats": []})
    assert json.loads((paths.tg_replies / "a.json").read_text()) == {"chats": []}


def test_unknown_ops_and_big_limits_are_refused(paths):
    assert "error" in tg_bridge.request(paths, "delete", timeout=0)
    assert tg_bridge.clamp(10_000) == tg_bridge.MAX_LIMIT


def test_no_watcher_means_a_clear_error(paths):
    result = tg_bridge.request(paths, "chats", timeout=0.1)
    assert "watcher did not answer" in result["error"]


def test_writing_is_refused_outside_owner_runs(paths, monkeypatch):
    monkeypatch.setenv(tg_bridge.KIND_ENV, "team_batch")
    result = tg_bridge.request(paths, "send", timeout=0, chat=1, text="hi")
    assert "owner" in result["error"]


def test_owner_runs_may_write(paths, monkeypatch):
    monkeypatch.setenv(tg_bridge.KIND_ENV, tg_bridge.OWNER_KIND)
    result = tg_bridge.request(paths, "send", timeout=0.1, chat=1, text="hi")
    assert "watcher did not answer" in result["error"]
