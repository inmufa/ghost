import ast
from pathlib import Path
from string import Formatter

from ghost.locales import TEXTS

SRC = Path(__file__).parent.parent / "src" / "ghost"


def _calls():
    for file in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text())):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "t"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                yield file.name, node


def _fields(text: str) -> set[str]:
    return {name.split(".")[0] for _, name, _, _ in Formatter().parse(text) if name}


def test_every_t_call_matches_its_text():
    wrong = []
    for name, node in _calls():
        key = node.args[0].value
        if key not in TEXTS:
            wrong.append(f"{name}:{node.lineno} unknown key {key}")
            continue
        if any(kw.arg is None for kw in node.keywords):
            continue
        given = {kw.arg for kw in node.keywords}
        missing = _fields(TEXTS[key]) - given
        if given and missing:
            wrong.append(f"{name}:{node.lineno} {key} lacks {missing}")
    assert not wrong, "\n".join(wrong)
