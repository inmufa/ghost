import pytest

from ghost import chat, closing, runner, saved, transcripts
from ghost.adopt import adopt


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    item = saved.create(paths, "flat")
    chat.bind(paths, "flat", "main", "abc")
    return item


def test_a_closed_task_keeps_its_session_and_new_work_reopens_it(paths, flat):
    closing.close(paths, "flat")
    assert saved.get(paths, "flat").archived
    assert chat.session(paths, "flat", "main") == "abc"
    runner.launch(paths, {"source": "bot", "text": "again"}, "flat")
    assert not saved.get(paths, "flat").archived


def test_a_task_with_work_stays_open(paths, flat):
    runner.launch(paths, {"source": "bot", "text": "x"}, "flat")
    with pytest.raises(ValueError, match="still has work"):
        closing.close(paths, "flat")
    assert not saved.get(paths, "flat").archived


def test_a_session_joins_the_unused_task_of_its_folder(
    paths, tmp_path, flat, monkeypatch
):
    repo = tmp_path / "shop"
    repo.mkdir()
    saved.create(paths, "shop", repo=str(repo))
    monkeypatch.setattr(transcripts, "find", lambda *_: tmp_path / "file")
    monkeypatch.setattr(
        transcripts,
        "read",
        lambda file: transcripts.Transcript("s1", "Shop work", str(repo), 0),
    )
    assert adopt(paths, tmp_path, "main", "s1").slug == "shop"
    assert chat.session(paths, "shop", "main") == "s1"
    assert adopt(paths, tmp_path, "main", "s2").slug == "shop-work"
