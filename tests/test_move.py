import json
import time

from ghost import chat, relocate, saved, worker
from ghost.paths import StatePaths

MAC = {"/Users/a/projects/ghost": "/srv/ghost", "/Users/a": "/home/g"}


def test_the_longest_folder_wins_and_only_whole_names_match():
    mapping = relocate.Mapping(MAC)
    assert mapping.text("/Users/a/projects/ghost/main") == "/srv/ghost/main"
    assert mapping.text("/Users/a/projects/ghost-two") == "/home/g/projects/ghost-two"
    assert mapping.text("/Users/ab/x") == "/Users/ab/x"


def test_state_and_chats_arrive_with_the_other_folders(tmp_path):
    paths = StatePaths(tmp_path / "state")
    paths.root.mkdir()
    (paths.root / "app").mkdir()
    (paths.root / "app" / "devices.json").write_text("{}")
    (paths.root / "bot.log").write_text("old")
    with saved.editing(paths) as found:
        found["shop"] = saved.Saved(
            "shop", "Shop", "code", "/Users/a/shop", created=time.time()
        )
    session = chat.begin(paths, "shop", "claude2")
    source = tmp_path / "claude" / "projects" / "-Users-a-shop"
    (source / "memory").mkdir(parents=True)
    (source / "memory" / "MEMORY.md").write_text("note")
    line = {"cwd": "/Users/a/shop", "text": "at /Users/a/shop"}
    (source / f"{session}.jsonl").write_text(json.dumps(line, separators=(",", ":")))

    out = tmp_path / "packed"
    taken = relocate.pack(
        paths, tmp_path / "claude", out, "claude2", relocate.Mapping(MAC)
    )
    there = tmp_path / "server-state"
    (there / "app").mkdir(parents=True)
    (there / "app" / "devices.json").write_text('{"server": 1}')
    relocate.unpack(out, there, tmp_path / "server-claude")

    assert taken == ["shop"]
    moved = tmp_path / "server-claude" / "projects" / "-home-g-shop"
    kept = json.loads((moved / f"{session}.jsonl").read_text())
    assert kept["cwd"] == "/home/g/shop"
    assert kept["text"] == "at /Users/a/shop"
    assert (moved / "memory" / "MEMORY.md").exists()
    assert saved.load(StatePaths(there))["shop"].repo == "/home/g/shop"
    assert json.loads((there / "app" / "devices.json").read_text()) == {"server": 1}
    assert not (there / "bot.log").exists()


def test_a_task_whose_folder_is_not_here_says_so(tmp_path):
    item = saved.Saved("shop", "Shop", "code", str(tmp_path / "gone"))
    job = worker.Job(None, StatePaths(tmp_path), tmp_path / "run.json", {}, item, None)
    text, outcome, _ = worker.work(job)
    assert outcome == "failed"
    assert str(tmp_path / "gone") in text
