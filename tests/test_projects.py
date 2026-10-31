import json

from ghost.projects import chat_projects, load_projects, route

SAMPLE = {
    "kigo": {
        "repo": "/r/kigo",
        "policy": "merge",
        "groups": {"-100": "g"},
        "dms": {"7": "a"},
    },
    "e-expert": {"repo": "/r/e", "policy": "mr", "dms": {"8": "b"}, "approver": 8},
    "skipped": "mdc-landing, ork",
}


def test_load_projects_ignores_entries_without_policy(tmp_path):
    file = tmp_path / "projects.json"
    file.write_text(json.dumps(SAMPLE))
    projects = load_projects(file)
    assert sorted(projects) == ["e-expert", "kigo"]
    assert projects["e-expert"].approver == 8


def test_chat_projects_maps_groups_and_dms(tmp_path):
    file = tmp_path / "projects.json"
    file.write_text(json.dumps(SAMPLE))
    mapping = chat_projects(load_projects(file))
    assert mapping == {-100: "kigo", 7: "kigo", 8: "e-expert"}


def test_route_picks_project_from_first_word():
    assert route("lapka deploy it") == ("lapka", "deploy it")
    assert route("Expert: fix the bug") == ("e-expert", "fix the bug")


def test_route_without_project_keeps_the_text():
    assert route("what is open?") == (None, "what is open?")
    assert route("kigo") == (None, "kigo")
