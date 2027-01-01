import pytest

from ghost import runner, saved, suggestions


@pytest.fixture
def flat(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    monkeypatch.setattr(runner, "spawn_worker", lambda run_file: None)
    saved.create(paths, "flat")
    suggestions.put(paths, "flat", {"source": "bot", "text": "find a flat"})


def test_an_answer_in_the_chat_carries_the_brief(paths, flat):
    text = suggestions.absorb(paths, "flat", "only two rooms")
    assert "find a flat" in text
    assert text.endswith("only two rooms")
    assert suggestions.absorb(paths, "flat", "more") == "more"
