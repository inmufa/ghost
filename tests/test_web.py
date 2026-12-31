import fcntl
from contextlib import contextmanager

import pytest

from ghost import claude_cmd, web
from ghost.cli import parser


def test_a_site_is_a_preset_or_an_address():
    assert web.address("hh") == web.SITES["hh"]
    assert web.address("example.com/a") == "https://example.com/a"


@pytest.mark.parametrize("site", ["file:///etc/passwd", "nowhere", "chrome://settings"])
def test_other_addresses_are_refused(site):
    with pytest.raises(web.WebError):
        web.address(site)


def test_a_second_job_does_not_share_the_profile(tmp_path):
    profile = tmp_path / "browser"
    with (tmp_path / "browser.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(web.WebError, match="busy"), web.opened(profile):
            pass


def test_the_profile_is_private(tmp_path):
    profile = tmp_path / "browser"
    with web._alone(profile):
        assert profile.stat().st_mode & 0o777 == web.PRIVATE


def test_a_saved_script_gets_the_page_and_its_arguments(tmp_path, monkeypatch):
    @contextmanager
    def opened(profile):
        yield "page"

    monkeypatch.setattr(web, "opened", opened)
    (tmp_path / "shop_price.py").write_text(
        '"""Price of a product."""\ndef run(page, args):\n    return f"{page} {args}"\n'
    )
    assert web.scripts(tmp_path) == ["shop_price | Price of a product."]
    assert web.run(tmp_path, tmp_path, "shop_price", ["1"]) == "page ['1']"


@pytest.mark.parametrize("name", ["missing", "../secret", "/etc/x"])
def test_only_saved_scripts_run(tmp_path, name):
    with pytest.raises(web.WebError):
        web.run(tmp_path, tmp_path, name, [])


def test_the_main_chat_has_no_browser():
    flags = claude_cmd.flags(plan_mode=False, router=True)
    assert flags[flags.index("--disallowedTools") + 1] == "Bash(ghost web *)"


def test_the_command_line():
    args = parser().parse_args(["web", "read", "hh.uz", "--links"])
    assert (args.action, args.target, args.links) == ("read", "hh.uz", True)
