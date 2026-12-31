import pytest

from ghost import policy, saved
from ghost.projects import load_projects
from ghost.settings import Settings


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "TASKS_HOME", tmp_path / "tasks")


def test_a_task_gets_its_own_folder(paths, tmp_path):
    item = saved.create(paths, "Flat Search", kind="research")
    assert item.slug == "flat-search"
    assert (tmp_path / "tasks" / "flat-search").is_dir()
    assert saved.get(paths, "flat-search").kind == "research"


def test_look_alikes_are_refused_unless_separate(paths, tmp_path):
    saved.create(paths, "flat-search")
    with pytest.raises(ValueError, match="same work"):
        saved.create(paths, "flat-search-tashkent")
    saved.create(paths, "flat-search-tashkent", separate=True)
    saved.create(paths, "shop", repo=str(tmp_path))
    with pytest.raises(ValueError, match="same work"):
        saved.create(paths, "landing", repo=str(tmp_path))


def test_reserved_and_unreadable_names_are_refused(paths):
    for name in ("general", "квартира"):
        with pytest.raises(ValueError, match=r"general|Latin"):
            saved.create(paths, name)


def test_projects_become_tasks_once_and_topics_find_them(paths):
    projects = load_projects(Settings(_env_file=None).projects_file)
    saved.ensure(paths, projects["kigo"])
    saved.update(paths, "kigo", topic=7)
    saved.ensure(paths, projects["kigo"])
    assert saved.by_topic(paths, 7) == "kigo"
    assert saved.by_topic(paths, None) == ""
    assert saved.get(paths, "kigo.team").topic == 7


def _usage(five, week, resets_at=10_000):
    return {
        "five_hour": {"pct": five, "resets_at": resets_at},
        "seven_day": {"pct": week, "resets_at": 90_000},
    }


def test_model_follows_the_level_and_the_limits():
    assert policy.pick("light", {}) == ("haiku", "low")
    assert policy.pick("normal", {}) == ("sonnet", "medium")
    assert policy.pick("hard", _usage(20, 30), now=1) == ("opus", "high")
    assert policy.pick("hard", _usage(75, 30), now=1) == ("sonnet", "high")
    assert policy.pick("hard", _usage(95, 30), now=9_500) == ("opus", "high")
    assert policy.parallel(_usage(20, 30)) == 3
    assert policy.parallel(_usage(20, 85)) == 1


def test_a_new_project_gets_its_folder_only_when_asked(paths, tmp_path):
    folder = tmp_path / "fresh"
    with pytest.raises(ValueError, match="folder does not exist"):
        saved.create(paths, "fresh", repo=str(folder))
    item = saved.create(paths, "fresh", repo=str(folder), make_folder=True)
    assert folder.is_dir()
    assert item.repo == str(folder)
