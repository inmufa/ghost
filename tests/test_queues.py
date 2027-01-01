import json

import pytest

from ghost import outbox, pending, questions


def test_outbox_drops_tool_noise_lines():
    raw = "Permission allow rule (x)\nWarning: no stdin data\nreal report"
    assert outbox.clean(raw) == "real report"


def test_outbox_put_then_waiting(paths):
    file = outbox.put(paths, "hello")
    assert outbox.waiting(paths) == [file]
    assert file.read_text() == "hello"


def test_outbox_chunks_long_text():
    parts = outbox.chunks("a" * 9000)
    assert [len(part) for part in parts] == [3600, 3600, 1800]


def test_pending_announces_once_then_approves(paths):
    (paths.pending / "EXPERT-1.txt").write_text("MR is ready")
    assert [d.key for d in pending.unannounced(paths)] == ["EXPERT-1"]
    pending.mark_announced(paths, "EXPERT-1")
    assert pending.unannounced(paths) == []
    assert pending.approve(paths, "EXPERT-1") is True
    assert (paths.approved / "EXPERT-1.txt").read_text() == "MR is ready"
    assert pending.approve(paths, "EXPERT-1") is False


def test_pending_cancel_moves_to_sent(paths):
    (paths.pending / "K-2.txt").write_text("draft")
    assert pending.cancel(paths, "K-2") is True
    assert (paths.sent / "K-2.cancelled").exists()


def test_pending_rejects_path_traversal_keys(paths):
    assert pending.approve(paths, "../secrets") is False
    assert pending.cancel(paths, "a/b") is False


@pytest.mark.parametrize("body", ["not json", '{"project": "x", "question": "q"}'])
def test_a_broken_question_does_not_hold_up_the_others(paths, body):
    (paths.questions / "a.json").write_text(body)
    good = {"project": "y", "question": "q", "options": ["one", "two"]}
    (paths.questions / "b.json").write_text(json.dumps(good))
    assert [q.key for q in questions.unannounced(paths)] == ["b"]
    assert (paths.questions / "a.bad").exists()


def test_the_state_folder_is_private(paths):
    assert paths.root.stat().st_mode & 0o077 == 0
