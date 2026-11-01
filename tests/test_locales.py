import re
from pathlib import Path

import pytest

from ghost.locales import TEXTS, t

SRC = Path(__file__).resolve().parents[1] / "src" / "ghost"
KEY_CALL = re.compile(r"""\bt\(\s*f?["']([a-z_.{}]+)["']""")
FORMAT_FIELD = re.compile(r"\{(\w+)\}")


def used_keys() -> set[str]:
    keys = set()
    for file in SRC.rglob("*.py"):
        for key in KEY_CALL.findall(file.read_text()):
            if "{" not in key:
                keys.add(key)
    return keys


def test_every_key_used_in_code_exists():
    assert used_keys() - TEXTS.keys() == set()


@pytest.mark.parametrize("key", sorted(TEXTS))
def test_placeholders_are_plain_names(key):
    for field in FORMAT_FIELD.findall(TEXTS[key]):
        assert field.isidentifier()


def test_t_fills_placeholders():
    assert t("ack", tag=t("project.tag", project="kigo")) == "Got it (<b>kigo</b>)."


def test_dynamic_button_and_command_keys_exist():
    for name in ("status", "pending", "stop", "queue", "account", "help"):
        assert f"command.{name}" in TEXTS
    for name in ("send", "cancel", "stop", "pause", "resume"):
        assert f"button.{name}" in TEXTS
