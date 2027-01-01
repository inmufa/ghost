"""Steps a run was refused, for the owner's tap on Allow.

An approval covers one run and exactly the steps the owner saw.
"""

import json
import re

from ghost import offers
from ghost.paths import StatePaths

MAX_STEPS = 3
MAX_CHARS = 2500
SHELL = "Bash"
WILDCARD = "*"
_PUSH = re.compile(r"\bgit\b.*\bpush\b|\bglab mr\b|\bgh pr\b")
TEXT = (
    "The owner approved the steps below, which were refused before. Do them exactly as "
    "written, then finish what depended on them. Nothing else is approved."
)


def _step(denial: dict) -> dict | None:
    tool, given = str(denial.get("tool_name") or ""), denial.get("tool_input") or {}
    if tool == SHELL:
        text = str(given.get("command") or "")
        # A finished branch gets its own Push button.
        return None if not text or _PUSH.search(text) else {"tool": tool, "text": text}
    target = given.get("file_path") or json.dumps(given, ensure_ascii=False)
    return {"tool": tool, "text": f"{tool}: {target}"} if tool else None


def steps(denials: list[dict]) -> list[dict]:
    """The refused steps that fit one message in full; others are not offered."""
    found, size = [], 0
    for denial in denials:
        step = _step(denial)
        if not step or step in found or size + len(step["text"]) > MAX_CHARS:
            continue
        found.append(step)
        size += len(step["text"])
    return found[:MAX_STEPS]


def keep(paths: StatePaths, task: str, denials: list[dict]) -> None:
    """Offer the steps of the task's newest run; older ones are out of date."""
    if found := steps(denials):
        offers.put(paths.refused, task, {"steps": found})
    else:
        offers.drop(paths.refused, task)


def approve(paths: StatePaths, task: str, key: str) -> dict | None:
    """The run payload for the approved steps."""
    item = offers.take(paths.refused, task, key)
    if item is None:
        return None
    listed = "\n\n".join(step["text"] for step in item["steps"])
    return {
        "source": "bot",
        "kind": "owner",
        "text": f"{TEXT}\n\n{listed}",
        "allow": [step["text"] for step in item["steps"] if step["tool"] == SHELL],
    }


def rules(commands: list[str]) -> list[str]:
    """Permission rules for exact commands; a wildcard would allow more than was seen."""
    return [f"{SHELL}({text})" for text in commands if WILDCARD not in text]
