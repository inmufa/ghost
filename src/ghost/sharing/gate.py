"""Stands before every tool call of a chat and lets it wait for a shared tool.

Claude Code runs this before the call, so the wait does not count into the time
limit of the command: `python -I -m ghost.sharing.gate take|end|end-all`.
"""

import argparse
import json
import os
import shlex
import sys
import time
from collections.abc import Mapping
from pathlib import Path

from ghost.locales import t
from ghost.paths import StatePaths
from ghost.sharing import chats, line, needs, processes

WAIT_LIMIT = 2 * 60 * 60
# A hook that runs out of time lets the call through, so it must end after our limit.
HOOK_LIMIT = WAIT_LIMIT + 10 * 60
MATCHER = "Bash|mcp__.*"


def hooks() -> dict:
    """The part of Claude Code's settings that puts the gate before the tools."""
    command = shlex.join([sys.executable, "-I", "-m", "ghost.sharing.gate", "take"])
    gate = {"type": "command", "command": command, "timeout": HOOK_LIMIT}
    return {"PreToolUse": [{"matcher": MATCHER, "hooks": [gate]}]}


def _profile() -> Path:
    from ghost.settings import get_settings  # noqa: PLC0415 - slow, rarely needed

    return get_settings().WEB_PROFILE


def _state() -> StatePaths:
    from ghost.settings import get_settings  # noqa: PLC0415 - slow, rarely needed

    return StatePaths(get_settings().STATE_DIR)


def _needed(call: dict) -> list[str]:
    args = call.get("tool_input") or {}
    cwd = Path(call.get("cwd") or ".")
    tools = needs.of_call(str(call.get("tool_name")), args, cwd=cwd, profile=_profile)
    if args.get("run_in_background"):
        # `ghost web` keeps its own turn for as long as it runs.
        return [one for one in tools if not needs.is_own_browser(one)]
    return tools


def _wait(
    paths: StatePaths, tools: list[str], use_id: str, env: Mapping[str, str], limit: int
) -> str:
    """Empty once all the tools are ours, else why the call must not run."""
    chat = chats.current(paths, env)
    ticket = line.Ticket(
        chat, line.Use(use_id, chat.process), processes.of(os.getpid())
    )
    step, deadline = chats.Step(chats.step_file(paths, env)), time.monotonic() + limit
    for tool in tools:
        name = needs.label(tool)
        is_ours = line.take(
            paths.line,
            tool,
            ticket,
            on_wait=lambda ahead, name=name: step.show(
                t("share.waiting", tool=name, name=ahead)
            ),
            limit=deadline - time.monotonic(),
        )
        if not is_ours:
            line.end(paths.line, use_id, keep=lambda _: 0)
            step.restore()
            return t("share.still_busy", tool=name.capitalize())
    step.restore()
    return ""


def take(call: dict, env: Mapping[str, str], *, limit: int = WAIT_LIMIT) -> str:
    """Empty when the call may run, else the reason it may not."""
    tools = _needed(call)
    if not tools:
        return ""
    names = " and ".join(dict.fromkeys(needs.label(tool) for tool in tools))
    if (call.get("tool_input") or {}).get("run_in_background"):
        return t("share.background", tool=names)
    try:
        return _wait(_state(), tools, str(call["tool_use_id"]), env, limit)
    except Exception as error:  # noqa: BLE001 - a broken line must not let two in
        return t("share.broken", tool=names, error=error)


def _deny(reason: str) -> str:
    answer = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }
    return json.dumps({"hookSpecificOutput": answer})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("take", "end", "end-all"))
    parser.add_argument("use", nargs="?", default="")
    parser.add_argument("--limit", type=int, default=WAIT_LIMIT)
    args = parser.parse_args()
    if args.action == "take":
        reason = take(json.load(sys.stdin), os.environ, limit=args.limit)
        if reason:
            sys.stdout.write(_deny(reason))
    elif args.action == "end":
        line.end(_state().line, args.use, keep=needs.keep)
    else:
        paths = _state()
        line.end_all(paths.line, chats.current(paths, os.environ).process)


if __name__ == "__main__":
    main()
