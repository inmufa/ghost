import subprocess
from pathlib import Path

import pytest

from ghost import look, saved


def _git(folder: Path, *args: str) -> None:
    who = ("-c", "user.name=a", "-c", "user.email=a@example.com")
    subprocess.run(["git", *who, "-C", str(folder), *args], check=True)


@pytest.fixture
def shop(paths, tmp_path, monkeypatch):
    """A home with one project in it that holds code and secrets."""
    home = tmp_path / "home"
    repo = home / "projects" / "shop"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "app.py").write_text('import os\nPASSWORD = "hunter2"\nprint(1)\n')
    (repo / ".gitignore").write_text("local.py\n")
    (repo / "local.py").write_text("code = 'left out'\n")
    (repo / ".env").write_text("SMS=hunter2\n")
    (home / "diary.txt").write_text("hunter2\n")
    (repo / "way-out.txt").symlink_to(home / "diary.txt")
    _git(repo, "init", "-q")
    _git(repo, "add", "-f", "src", ".gitignore", ".env")
    _git(repo, "commit", "-qm", "feat: first")
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setenv("HOME", str(home))
    return repo


def test_a_project_is_found_by_its_name_path_or_task(paths, shop):
    saved.create(paths, "store", repo=str(shop))
    for name in ("shop", str(shop), "~/projects/shop", "store"):
        assert look.folder(paths, name).path == shop.resolve()


@pytest.mark.parametrize(
    "name", ["", "/", "~", "..", "../..", "~/.config", "~/projects/..", "nothing"]
)
def test_other_folders_stay_closed(paths, shop, name):
    (shop.parent.parent / ".config").mkdir()
    try:
        found = look.folder(paths, name).path
    except look.LookError:
        return
    assert found.is_relative_to(shop.parent.resolve())


def test_a_task_in_the_home_folder_does_not_open_it(paths, shop):
    home = shop.parent.parent
    saved.create(paths, "errands", repo=str(home))
    with pytest.raises(look.LookError):
        look.folder(paths, "errands")
    with pytest.raises(look.LookError):
        look.folder(paths, str(home))


def test_the_overview_tells_branch_changes_and_commits(paths, shop):
    (shop / "src" / "new.py").write_text("x = 1\n")
    text = look.overview(look.folder(paths, "shop"))
    assert "feat: first" in text
    assert "src/new.py" in text


def test_a_file_is_shown_with_its_secrets_covered(paths, shop):
    where = look.folder(paths, "shop")
    text = look.show(where, "src/app.py", 2)
    assert "3  print(1)" in text
    assert "import os" not in text
    assert "hunter2" not in text


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        "src/../.env",
        "../../diary.txt",
        "way-out.txt",
        "local.py",
        ".git/config",
        "src",
        "/etc/hosts",
    ],
)
def test_private_and_outside_files_are_refused(paths, shop, name):
    with pytest.raises(look.LookError):
        look.show(look.folder(paths, "shop"), name, 1)


def test_search_changes_and_commits_hide_secrets(paths, shop):
    where = look.folder(paths, "shop")
    (shop / ".env").write_text("SMS=hunter2-new\n")
    (shop / "src" / "app.py").write_text('SECRET = "hunter2"\nprint(2)\n')
    head = look._git(shop, "rev-parse", "HEAD")
    found = look.find(where, "hunter2")
    changed = look.changes(where)
    commit = look.commit(where, head)
    assert "src/app.py" in found
    assert "print(2)" in changed
    assert "feat: first" in commit
    assert "hunter2" not in found + changed + commit
    assert ".env" not in found + changed + commit


@pytest.mark.parametrize("sha", ["HEAD", "--output=x", "abc", "main:.env"])
def test_only_a_commit_id_is_taken(paths, shop, sha):
    with pytest.raises(look.LookError):
        look.commit(look.folder(paths, "shop"), sha)


def test_words_that_look_like_an_option_are_only_words(paths, shop):
    assert look.find(look.folder(paths, "shop"), "--help") == "not found"


def test_file_names_are_found_by_a_word(paths, shop):
    assert look.files(look.folder(paths, "shop"), "APP") == "src/app.py"
