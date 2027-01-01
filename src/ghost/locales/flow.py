TEXTS = {
    "status.sessions": "<b>Running</b>: {running}",
    "worker.stopped": "Stopped after the current command finished.",
    "compact.done": (
        "Compacted **{project}**: about {before} tokens of history became a short "
        "summary. The same session goes on."
    ),
    "worker.open": (
        "This session is open in a Claude window right now, and two writers would "
        "split it. Close it there (or run `ghost close {slug}`), then send the "
        "message again."
    ),
    "started": "<b>From the main chat</b>\n{text}",
    "hold.on": (
        "**Claude limit reached.** New team messages wait until {until} and are "
        "then handled together."
    ),
    "live.waiting": (
        "This session is open in a window and waits for your OK there "
        "(terminal or Claude app)."
    ),
    "live.compact": "This session is open in a window; it compacts there by itself.",
    "live.gone": "The window closed before the session answered. Send it again.",
    "model.current": "Model: <b>{name}</b> · effort: <b>{effort}</b>",
    "effort.button": "effort {name}",
    "effort.chosen": "Effort: {name}",
    "account.head": "<b>Claude accounts</b>\n{lines}",
    "account.line": "- <b>{name}</b>{mark}: 5h {five} · week {week}",
    "account.mark": " (active)",
    "account.window": "{pct}% (resets in {left})",
    "account.no_data": "no data",
    "account.switch": "Switch to {name}",
    "account.continue": "Continue on {name}",
    "account.switched": "Now working on <b>{name}</b>.",
    "account.resumed": "Switched to <b>{name}</b> and continuing the task.",
    "account.gone": "Switched to <b>{name}</b>. The task was already handled.",
    "limit.hit": "<b>{account} hit its usage limit.</b>\n<i>{text}</i>",
    "followup.head": "<b>Follow-up</b> on your task <i>{ask}</i>\n{lines}",
    "followup.line": "- {sender}: {text}",
    "followup.continue": "Continue the task",
    "followup.ignore": "Ignore",
    "followup.ignored": "Ignored.",
    "followup.gone": "Already handled.",
    "followup.continued": "The task goes on with it.",
    "followup.queued": "Queued behind the running task.",
    "followup.started": "Started. The result comes to the app.",
    "wait.cancel": "Cancel {index}",
    "wait.cancelled": "Wait cancelled.",
    "wait.done": "**Done**: {say}\n```\n{output}\n```",
    "wait.failed": "**Failed**: {say}\n```\n{output}\n```",
    "wait.timeout": "**Timed out** after {tries} checks: {say}\n```\n{output}\n```",
    "share.waiting": "waiting for {tool}, {name} is using it",
    "share.still_busy": "{tool} is still busy. Nothing was run. Tell the owner, or "
    "go on with something else and try again later.",
    "share.background": "This uses {tool}, which only one chat may use at a time. "
    "Run it in the foreground, so that it keeps its turn.",
    "share.broken": "Ghost could not check whether {tool} is free, so nothing was "
    "run: {error}",
    "share.window": "an open window",
    "share.terminal": "the terminal",
    "outcome.limit": "limit reached",
    "outcome.failed": "failed",
    "outcome.cancelled": "stopped",
}
