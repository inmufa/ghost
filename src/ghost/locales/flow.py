TEXTS = {
    "command.queue": "Messages waiting to run",
    "command.account": "Claude accounts and their limits",
    "queue.empty": "Nothing is waiting.",
    "queue.head": (
        "<b>Queue</b>: {count} stacked, {live} waiting for the running task\n{lines}"
    ),
    "queue.line": "- {text}",
    "queue.dropped": "Dropped {count} stacked message(s).",
    "button.queue_send": "Run now",
    "button.queue_drop": "Drop all",
    "send.after_step": "Runs as soon as the current command finishes.",
    "send.behind": "Runs right after the current task.",
    "send.started": "Started.",
    "worker.stopped": "Stopped after the current command finished.",
    "compact.cold": (
        "The thread is already cold, so the next message starts fresh from a short "
        "digest. Nothing to compact."
    ),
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
    "outcome.limit": "limit reached",
    "outcome.failed": "failed",
    "outcome.cancelled": "stopped",
}
