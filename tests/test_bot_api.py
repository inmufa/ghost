"""Every bot call in the code exists in the installed aiogram."""

import ast
import inspect
from pathlib import Path

import pytest
from aiogram import Bot

SOURCE = Path(__file__).parents[1] / "src" / "ghost"


def bot_calls() -> list[tuple[str, tuple[str, ...]]]:
    found = set()
    for path in SOURCE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call) or not isinstance(
                node.func, ast.Attribute
            ):
                continue
            owner = node.func.value
            name = getattr(owner, "id", "") or getattr(owner, "attr", "")
            if name == "bot":
                names = tuple(k.arg for k in node.keywords if k.arg)
                found.add((node.func.attr, names))
    return sorted(found)


@pytest.mark.parametrize(("method", "names"), bot_calls())
def test_bot_call_exists(method: str, names: tuple[str, ...]) -> None:
    parameters = inspect.signature(getattr(Bot, method)).parameters
    assert set(names) <= set(parameters)


def test_calls_on_the_bot_are_found() -> None:
    assert "delete_my_commands" in {method for method, _ in bot_calls()}
