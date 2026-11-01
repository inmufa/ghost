import json
import re
from pathlib import Path
from urllib.parse import urlparse

THINKING = "thinking"
SHORT = 40
DETAIL = 200
_RUN_FILE = re.compile(r"\S*/runs/\w+/\d+\.json")

_BASH_RULES = (
    (r"git (pull|fetch|clone)", "pulling the repo"),
    (r"git push", "pushing"),
    (r"git (commit|add)", "committing"),
    (r"git (log|diff|status|show)", "checking git history"),
    (r"pytest|ruff|mypy|npm (test|run)|make test", "running checks"),
    (r"systemctl", "managing a service"),
    (r"curl|wget", "calling a URL"),
    (r"gh |glab ", "talking to the git host"),
)


def scrub(text: str) -> str:
    """Hide internal run-file paths from anything shown in chat."""
    return _RUN_FILE.sub("the task", text)


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SHORT else text[: SHORT - 1] + "…"


def _bash(command: str) -> str:
    for pattern, label in _BASH_RULES:
        if re.search(pattern, command):
            return label
    return "running a command"


def _search(args: dict) -> str:
    return f"searching the web: {_short(str(args.get('query', '')))}".rstrip(": ")


def _fetch(args: dict) -> str:
    host = urlparse(str(args.get("url", ""))).netloc
    return f"reading {host}" if host else "reading a web page"


def _shown(args: dict) -> str:
    """File name for the status line; run files are shown as the task."""
    name = _name(args)
    return "task" if Path(name).stem.isdigit() else name


def _name(args: dict) -> str:
    return Path(str(args.get("file_path", "a file"))).name


_LABELS = {
    "WebSearch": _search,
    "WebFetch": _fetch,
    "Bash": lambda args: _bash(str(args.get("command", ""))),
    "Read": lambda args: f"reading {_shown(args)}",
    "Edit": lambda args: f"editing {_name(args)}",
    "Write": lambda args: f"editing {_name(args)}",
    "Grep": lambda _: "searching the code",
    "Glob": lambda _: "searching the code",
    "Agent": lambda _: "delegating to a helper",
    "Task": lambda _: "delegating to a helper",
}


def label_for(tool: str, args: dict) -> str:
    if tool in _LABELS:
        return _LABELS[tool](args)
    if tool.startswith("mcp__"):
        return f"using {tool.split('__')[1].replace('_', ' ')}"
    return f"using {tool}"


def of_event(event: dict) -> str | None:
    """The activity label a stream-json event implies, or None."""
    if event.get("type") != "assistant":
        return None
    label = None
    for block in event.get("message", {}).get("content", []):
        if block.get("type") == "tool_use":
            label = label_for(block.get("name", ""), block.get("input") or {})
        elif block.get("type") in {"thinking", "text"} and label is None:
            label = THINKING
    return label


def entries_of(event: dict) -> list[dict]:
    """Ordered chat entries of an assistant event: its text and its tool calls."""
    if event.get("type") != "assistant":
        return []
    found = []
    for block in event.get("message", {}).get("content", []):
        kind = block.get("type")
        if kind == "text" and str(block.get("text", "")).strip():
            found.append({"kind": "text", "text": scrub(str(block["text"]).strip())})
        elif kind == "tool_use":
            args = block.get("input") or {}
            name = block.get("name", "")
            detail = str(args.get("command", "")) if name == "Bash" else ""
            found.append(
                {
                    "kind": "tool",
                    "text": label_for(name, args),
                    "detail": scrub(detail.strip())[:DETAIL],
                }
            )
    return found


def result_of(line: str) -> str | None:
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if isinstance(event, dict) and event.get("type") == "result":
        return str(event.get("result") or "")
    return None


def usage_of(line: str) -> dict | None:
    """Cost and token totals from a stream-json result event, or None."""
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if not isinstance(event, dict) or event.get("type") != "result":
        return None
    raw = event.get("usage") or {}
    fields = (
        "input_tokens",
        "output_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
    )
    usage = {name: int(raw.get(name) or 0) for name in fields}
    usage["cost"] = float(event.get("total_cost_usd") or 0)
    usage["turns"] = int(event.get("num_turns") or 0)
    return usage


def session_of(line: str) -> str:
    """Session id from a stream-json result event, or empty."""
    try:
        event = json.loads(line)
    except ValueError:
        return ""
    if not isinstance(event, dict) or event.get("type") != "result":
        return ""
    return str(event.get("session_id") or "")


def context_of(event: dict) -> int:
    """Tokens in the context after an assistant turn (input + cache), 0 if not one."""
    if event.get("type") != "assistant":
        return 0
    raw = (event.get("message") or {}).get("usage") or {}
    keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    return sum(int(raw.get(key) or 0) for key in keys)


def window_of(line: str) -> int:
    """Context window size from a stream-json result event, 0 if unknown."""
    try:
        event = json.loads(line)
    except ValueError:
        return 0
    if not isinstance(event, dict) or event.get("type") != "result":
        return 0
    used = event.get("modelUsage") or {}
    sizes = [
        int(m.get("contextWindow") or 0) for m in used.values() if isinstance(m, dict)
    ]
    return max(sizes, default=0)
