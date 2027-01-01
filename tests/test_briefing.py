import json
import os
import time
from datetime import UTC, datetime

import pytest

from ghost import (
    briefing,
    chat,
    files,
    followups,
    plans,
    reminders,
    saved,
    talk,
    transcripts,
)
from ghost.settings import Settings

SESSION = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def world(paths, tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")
    windows: list[dict] = []
    monkeypatch.setattr(transcripts, "open_windows", lambda *_: windows)
    projects = tmp_path / "projects.json"
    projects.write_text("{}")
    settings = Settings(
        STATE_DIR=paths.root,
        TOKENS_DIR=tmp_path / "tokens",
        ACCOUNTS={"main": tmp_path / "account"},
        _env_file=None,
    )
    monkeypatch.setattr(Settings, "projects_file", projects)
    return settings, windows


def _session(settings, session: str, rows: list[tuple[str, str]], at: float = 0):
    folder = settings.ACCOUNTS["main"] / "projects" / "x"
    folder.mkdir(parents=True, exist_ok=True)
    moment = at or time.time()
    stamp = datetime.fromtimestamp(moment, UTC).isoformat()
    lines = [
        json.dumps(
            {
                "type": side,
                "timestamp": stamp,
                "cwd": "/usr",
                "customTitle": "Bank sign-in",
                "message": {"role": side, "content": text},
            },
            separators=(",", ":"),
        )
        for side, text in rows
    ]
    file = folder / f"{session}.jsonl"
    file.write_text("\n".join(lines))
    os.utime(file, (moment, moment))


def test_a_task_is_told_with_its_last_words_and_state(paths, world):
    saved.create(paths, "trip", title="Trip to the sea")
    talk.add(paths, "trip", "me", "find a flat")
    talk.add(paths, "trip", "ghost", "found two flats")
    text = briefing.text(world[0], paths)
    assert 'trip "Trip to the sea"' in text
    assert "find a flat" in text
    assert "found two flats" in text
    assert "nothing runs" in text


def test_newer_words_of_a_window_win(paths, world):
    settings, windows = world
    saved.create(paths, "trip")
    chat.bind(paths, "trip", "main", SESSION)
    talk.add(paths, "trip", "me", "find a flat")
    rows = [("user", "book the second"), ("assistant", "booked")]
    _session(settings, SESSION, rows, at=time.time() + 600)
    windows.append({"sessionId": SESSION, "pid": 1, "status": "busy"})
    text = briefing.text(settings, paths)
    assert "book the second" in text
    assert "find a flat" not in text
    assert "WORKING there now" in text


def test_windows_without_a_task_are_told_too(paths, world):
    settings, windows = world
    _session(settings, OTHER, [("user", "retry the login"), ("assistant", "trying")])
    windows.append({"sessionId": OTHER, "pid": 1, "status": "idle"})
    text = briefing.text(settings, paths)
    assert "retry the login" in text
    assert "waits for the owner's next words there" in text


def test_what_waits_for_the_owner_comes_with_its_key(paths, world):
    saved.create(paths, "trip")
    body = {"project": "trip", "question": "Which flat?", "options": ["A", "B"]}
    files.write_json(paths.questions / "trip-flat.json", body)
    plans.save(paths, "17", "trip", "ask the landlord", [])
    watch = {"key": "1", "project": "trip", "ask": "the flat"}
    followups.park(paths, watch, [{"from": "Anvar", "text": "any news?"}])
    reminders.add(paths, time.time() + 600, "call the landlord")
    text = briefing.text(world[0], paths)
    assert "question trip-flat" in text
    assert "A | B" in text
    assert "plan 17" in text
    assert "follow-up" in text
    assert "call the landlord" in text


def test_secrets_in_a_chat_are_covered(paths, world):
    saved.create(paths, "trip")
    talk.add(paths, "trip", "me", "use 123456789:AAHrZ3kq8mN2vX7cLp0wQyTfGbJdEsUiOaB")
    assert "AAHrZ3kq8" not in briefing.text(world[0], paths)


def test_what_the_program_adds_is_not_taken_for_the_owners_words(tmp_path):
    rows = [
        {"type": "user", "message": {"content": "fix the page"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}},
        {"type": "user", "isMeta": True, "message": {"content": "meta"}},
        {
            "type": "user",
            "message": {"content": "<system-reminder>x</system-reminder>"},
        },
        {"type": "user", "message": {"content": [{"type": "tool_result"}]}},
        {"type": "assistant", "isSidechain": True, "message": {"content": "helper"}},
    ]
    file = tmp_path / "s.jsonl"
    file.write_text("\n".join([*map(json.dumps, rows), "{broken"]))
    found = transcripts.words(file)
    assert (found.asked, found.answered) == ("fix the page", "ok")
