"""The claude command line for a worker, cut to what a run actually needs.

Every turn re-reads the baseline (system prompt, tool schemas, hooks), so the
baseline is kept small: no user hooks or plugins, a short tool list, one MCP server.
"""

import json
from pathlib import Path

AUTOCOMPACT_TOKENS = "100000"
MCP_KEEP = ("synapsse",)
CLAUDE_JSON = Path.home() / ".claude.json"
WORK_TOOLS = "Bash,Read,Edit,Write,WebSearch,ToolSearch"
READ_TOOLS = "Bash,Read,ToolSearch"
READ_ONLY_TOOLS = (
    "Read Grep Glob Bash(git log:*) Bash(git diff:*) Bash(git status:*) "
    "Bash(git show:*) Bash(glab issue view:*) Bash(glab mr view:*) "
    "Bash(gh issue view:*) Bash(gh pr view:*) Bash(glab issue list:*) "
    "Bash(glab mr list:*) Bash(gh issue list:*) Bash(gh pr list:*)"
)


NO_HOOKS = json.dumps({"disableAllHooks": True})


def lean_flags(state_dir: Path, source: Path = CLAUDE_JSON) -> list[str]:
    try:
        servers = json.loads(source.read_text()).get("mcpServers") or {}
    except (OSError, ValueError, AttributeError):
        servers = {}
    kept = {name: servers[name] for name in MCP_KEEP if name in servers}
    target = state_dir / "worker-mcp.json"
    target.write_text(json.dumps({"mcpServers": kept}))
    target.chmod(0o600)
    return [
        "--strict-mcp-config",
        "--mcp-config",
        str(target),
        "--disable-slash-commands",
        "--setting-sources",
        "project,local",
        "--settings",
        NO_HOOKS,
    ]


def flags(*, plan_mode: bool, model: str = "", effort: str = "") -> list[str]:
    extra = ["--model", model] if model else []
    if effort:
        extra += ["--effort", effort]
    if plan_mode:
        return [
            "--permission-mode",
            "plan",
            "--tools",
            READ_TOOLS,
            "--allowedTools",
            READ_ONLY_TOOLS,
            *extra,
        ]
    return ["--dangerously-skip-permissions", "--tools", WORK_TOOLS, *extra]


def build(
    claude_bin: str,
    state_dir: Path,
    *,
    read_only: bool,
    model: str,
    effort: str = "",
    resume: str = "",
) -> list[str]:
    return [
        claude_bin,
        "-p",
        "--autocompact",
        AUTOCOMPACT_TOKENS,
        *flags(plan_mode=read_only, model=model, effort=effort),
        *lean_flags(state_dir),
        *(["--resume", resume] if resume else []),
    ]
