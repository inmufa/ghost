import json
import os

from ghost.projects import (
    ProjectRegistry,
    chat_projects,
    load_projects,
)

SAMPLE = {
    "kigo": {
        "repo": "/r/kigo",
        "policy": "merge",
        "aliases": ["kg"],
        "groups": {"-100": "g"},
        "dms": {"7": "a"},
    },
    "e-expert": {
        "repo": "/r/e",
        "policy": "mr",
        "aliases": ["expert"],
        "dms": {"8": "b"},
        "approver": 8,
    },
    "skipped": "mdc-landing, ork",
}


def write(tmp_path, data):
    file = tmp_path / "projects.json"
    file.write_text(json.dumps(data))
    return file


def test_load_projects_ignores_entries_without_policy(tmp_path):
    projects = load_projects(write(tmp_path, SAMPLE))
    assert sorted(projects) == ["e-expert", "kigo"]
    assert projects["e-expert"].approver == 8


def test_the_project_name_is_always_an_alias(tmp_path):
    projects = load_projects(write(tmp_path, SAMPLE))
    assert projects["kigo"].aliases == {"kigo", "kg"}


def test_chat_projects_maps_groups_and_dms(tmp_path):
    mapping = chat_projects(load_projects(write(tmp_path, SAMPLE)))
    assert mapping == {-100: "kigo", 7: "kigo", 8: "e-expert"}


def move_clock(file):
    """A later mtime: two quick writes can share one on Linux."""
    later = file.stat().st_mtime + 1
    os.utime(file, (later, later))


def test_registry_picks_up_a_new_project_without_restart(tmp_path):
    file = write(tmp_path, SAMPLE)
    registry = ProjectRegistry(file)
    assert "newone" not in registry.get()
    changed = {**SAMPLE, "newone": {"repo": "/r/n", "policy": "pr"}}
    file.write_text(json.dumps(changed))
    move_clock(file)
    assert "newone" in registry.get()


def test_registry_keeps_the_old_list_while_the_file_is_broken(tmp_path):
    file = write(tmp_path, SAMPLE)
    registry = ProjectRegistry(file)
    before = set(registry.get())
    file.write_text("{ not json")
    move_clock(file)
    assert set(registry.get()) == before
