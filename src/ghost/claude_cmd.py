"""The claude command line for a run of a saved session."""

import json
import os
from pathlib import Path

AUTOCOMPACT_TOKENS = "150000"
MCP_KEEP = ("exa", "synapsse")
DEFAULT_JSON = Path.home() / ".claude.json"
ROUTER_TOOLS = "Bash,Read"
# The main chat reads the team's words too, so it gets these commands and no other.
ROUTER_COMMANDS = (
    "ls",
    "show",
    "state",
    "look",
    "sessions",
    "limits",
    "new",
    "run",
    "suggest",
    "rename",
    "adopt",
    "archive",
    "stop",
    "close",
    "answer",
    "plan",
    "followup",
    "waits",
    "remind",
)
READ_TOOLS = "Bash,Read,ToolSearch"
READ_ONLY_TOOLS = (
    "Read Grep Glob Bash(git log:*) Bash(git diff:*) Bash(git status:*) "
    "Bash(git show:*) Bash(glab issue view:*) Bash(glab mr view:*) "
    "Bash(gh issue view:*) Bash(gh pr view:*) Bash(glab issue list:*) "
    "Bash(glab mr list:*) Bash(gh issue list:*) Bash(gh pr list:*)"
)
NEVER = ("Agent", "AskUserQuestion", "EnterWorktree")
PUSH = (
    "Bash(git push)",
    "Bash(git push *)",
    "Bash(git -C * push)",
    "Bash(git -C * push *)",
    "Bash(glab mr create *)",
    "Bash(glab mr merge *)",
    "Bash(gh pr create *)",
    "Bash(gh pr merge *)",
)


def _servers(source: Path) -> dict:
    try:
        return json.loads(source.read_text()).get("mcpServers") or {}
    except (OSError, ValueError, AttributeError):
        return {}


def connectors(state_dir: Path, sources: list[Path], keep: tuple[str, ...]) -> Path:
    """Copy the few connectors a run needs into a private file."""
    known = {}
    for source in sources:
        known = {**_servers(source), **known}
    body = {"mcpServers": {name: known[name] for name in keep if name in known}}
    target = state_dir / ("mcp-tasks.json" if keep else "mcp-none.json")
    staging = target.with_suffix(f".{os.getpid()}.tmp")
    staging.touch(mode=0o600)
    staging.chmod(0o600)
    staging.write_text(json.dumps(body))
    staging.replace(target)
    return target


def router_flags(readable: list[Path]) -> list[str]:
    """Without the owner's settings it is a third smaller; dontAsk refuses all that is
    not listed, so their permission rules are not needed here."""
    allowed = [f"Bash(ghost {name}:*)" for name in ROUTER_COMMANDS]
    allowed += [f"Read(/{folder}/**)" for folder in readable]
    return [
        "--setting-sources",
        "project",
        "--permission-mode",
        "dontAsk",
        "--tools",
        ROUTER_TOOLS,
        "--allowedTools",
        ",".join(allowed),
    ]


def flags(*, plan_mode: bool, allow_push: bool = False) -> list[str]:
    if plan_mode:
        return [
            "--permission-mode",
            "plan",
            "--tools",
            READ_TOOLS,
            "--allowedTools",
            READ_ONLY_TOOLS,
        ]
    denied = [*NEVER, *(() if allow_push else PUSH)]
    return [
        "--permission-mode",
        "auto",
        "--permission-prompts=none",
        "--disallowedTools",
        ",".join(denied),
    ]


def build(  # noqa: PLR0913
    claude_bin: str,
    *,
    session: str,
    resume: bool,
    title: str,
    model: str,
    effort: str,
    rules: str,
    mcp_file: Path,
    mode_flags: list[str],
    settings: dict | None = None,
) -> list[str]:
    return [
        claude_bin,
        "-p",
        *(["--resume", session] if resume else ["--session-id", session]),
        f"--name={title}",
        "--autocompact",
        AUTOCOMPACT_TOKENS,
        "--model",
        model,
        "--effort",
        effort,
        "--strict-mcp-config",
        "--mcp-config",
        str(mcp_file),
        *(["--append-system-prompt", rules] if rules else []),
        *(["--settings", json.dumps(settings)] if settings else []),
        *mode_flags,
    ]
