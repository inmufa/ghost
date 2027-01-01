TEXTS = {
    "command.queue": "Messages waiting to run",
    "command.account": "Claude accounts and their limits",
    "queue.empty": "Nothing is waiting.",
    "queue.head": (
        "<b>Queue</b>: {count} stacked, {live} waiting for the running task\n{lines}"
    ),
    "queue.line": "- {text}",
    "queue.slot": "{slot}: {count} stacked, {live} waiting for its running task",
    "queue.all": "<b>Queue</b>\n{lines}",
    "session.line": "<b>{slot}</b>: {text}",
    "command.sessions": "Sessions: see them all and switch",
    "sessions.head": (
        "<b>Sessions</b> run side by side; switching never stops one.\n"
        "Tap a task to open its topic. A plus takes over a recent session from the "
        "terminal."
    ),
    "session.button": "{slot} · {state}{mark}",
    "session.current": " · current",
    "session.running": "running",
    "session.queued": "queued",
    "session.warm": "has a thread",
    "session.idle": "idle",
    "session.stop": "Stop",
    "session.chosen": "Now talking to {slot}. Other sessions keep running.",
    "session.stopping": "{slot} stops after its current command.",
    "status.sessions": "<b>Running</b>: {running}",
    "queue.dropped": "Dropped {count} stacked message(s).",
    "button.queue_send": "Run now",
    "button.queue_drop": "Drop all",
    "send.after_step": "Runs as soon as the current command finishes.",
    "send.behind": "Runs right after the current task.",
    "send.started": "Started.",
    "send.cut_in": (
        "Your message is waiting for a long command. Stopping the task at the next "
        "step (at most a minute), then your message runs."
    ),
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
    "routed": 'Goes to <a href="{link}">{slot}</a>.',
    "started": "<b>From the main chat</b>\n{text}",
    "button.push": "Push {branch}",
    "push.started": "Approved, pushing",
    "push.stale": "The branch changed since then. Ask for the push again.",
    "session.adopt": "+ {title}",
    "command.close": "Close a finished task and remove its topic",
    "suggest.head": "<b>Start this?</b> Or write here to change it.\n\n{text}",
    "suggest.start": "Start",
    "suggest.skip": "Skip",
    "suggest.started": "Starting",
    "suggest.skipped": "Skipped",
    "suggest.stale": "This one is no longer open",
    "allow.head": "<b>This step was refused. Allow it once?</b>\n{steps}",
    "allow.yes": "Allow",
    "allow.no": "Skip",
    "allow.started": "Allowed, running",
    "allow.skipped": "Skipped",
    "allow.stale": "This one is no longer open",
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
    "mirror.ask": "<blockquote expandable><b>In the window:</b> {text}</blockquote>",
    "mirror.continues": "<b>The session continues in its window</b>",
    "mirror.stopped": "<i>stopped</i>",
    "mirror.failed": "<i>ended with an error</i>",
    "topic.ready": "<b>{title}</b>\nWrite here to talk to this session.\n<i>{folder}</i>",
    "topic.linked": (
        "<b>{title}</b>\nThis is the session open in your window. Write here and it "
        "answers here.\n<i>{folder}</i>"
    ),
    "close.usage": "Send /close inside a topic, or <code>/close task-name</code>.",
    "close.done": (
        "Closed <b>{title}</b>. Its session is kept: ask me to continue "
        "<code>{slug}</code> and the topic comes back."
    ),
    "session.adopted": "<b>{title}</b> is a task now, with its own topic.",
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
    "command.waits": "Background waits and their cancel buttons",
    "waits.none": "No background waits.",
    "waits.head": "<b>Waiting in the background</b>\n{lines}",
    "waits.line": "{index}. {say} ({project}, every {every}s, {left} left, {tries} checks)",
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
