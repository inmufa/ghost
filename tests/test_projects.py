import json

from ghost.projects import (
    Project,
    ProjectRegistry,
    all_aliases,
    chat_projects,
    load_projects,
    route,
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
    assert all_aliases(projects) == ["e-expert", "expert", "kg", "kigo"]


def test_chat_projects_maps_groups_and_dms(tmp_path):
    mapping = chat_projects(load_projects(write(tmp_path, SAMPLE)))
    assert mapping == {-100: "kigo", 7: "kigo", 8: "e-expert"}


def test_route_picks_the_project_from_any_alias(tmp_path):
    projects = load_projects(write(tmp_path, SAMPLE))
    assert route("kg deploy it", projects) == ("kigo", "deploy it")
    assert route("Expert: fix the bug", projects) == ("e-expert", "fix the bug")


def test_route_without_a_project_keeps_the_text(tmp_path):
    projects = load_projects(write(tmp_path, SAMPLE))
    assert route("what is open?", projects) == (None, "what is open?")
    assert route("kigo", projects) == (None, "kigo")


def test_registry_picks_up_a_new_project_without_restart(tmp_path):
    file = write(tmp_path, SAMPLE)
    registry = ProjectRegistry(file)
    assert "newone" not in registry.get()
    changed = {**SAMPLE, "newone": {"repo": "/r/n", "policy": "pr"}}
    file.write_text(json.dumps(changed))
    file.touch()
    assert "newone" in registry.get()


def test_registry_keeps_the_old_list_while_the_file_is_broken(tmp_path):
    file = write(tmp_path, SAMPLE)
    registry = ProjectRegistry(file)
    before = set(registry.get())
    file.write_text("{ not json")
    file.touch()
    assert set(registry.get()) == before


def test_a_project_named_mid_sentence_is_left_to_the_main_chat():
    kigo = Project(
        "kigo", "/r", "p", frozenset(), frozenset(), None, frozenset({"kigo"})
    )
    lapka = Project(
        "lapka", "/r", "p", frozenset(), frozenset(), None, frozenset({"lapka"})
    )
    both = {"kigo": kigo, "lapka": lapka}
    text = "are all the tasks from kigo done?"
    assert route(text, both) == (None, text)
    assert route("kigo and lapka status", both)[0] == "kigo"
    assert route("what is open?", both)[0] is None
