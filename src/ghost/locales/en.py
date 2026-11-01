TEXTS = {
    "help": (
        "<b>Ghost is online</b>\n\n"
        "Send a command as text, or a voice note in English. Start with a project to "
        "pick it: {projects}. Without one, Ghost works out the project itself. "
        "To add, change or remove a project, just tell Ghost.\n\n"
        "/status - worker, queue and drafts\n"
        "/projects - configured projects\n"
        "/chats name - find chat IDs by name\n"
        "/pending - drafts waiting for your approval\n"
        "/tasks - task ledger, /retry id - run one again\n"
        "/compact [project] [focus] - shrink the conversation to a summary\n"
        "/log - last runs, /doctor - health check\n"
        "/remind in 30m text - reminder, /intent - keyword watches\n"
        "/new - start a fresh conversation, /clear - stop and start fresh\n"
        "/stop - kill the running worker and cancel the queue\n"
        "/send - run stacked messages now\n"
        "/pause - hold new work, /resume - release it"
    ),
    "unknown": "Send text or an English voice note. /help lists the rest.",
    "ack": "Got it{tag}.",
    "project.tag": " (<b>{project}</b>)",
    "status": (
        "<b>Worker</b>: {worker}\n"
        "<b>Paused</b>: {paused}\n"
        "<b>Queued tasks</b>: {queued}\n"
        "<b>Reports waiting</b>: {reports}\n"
        "<b>Drafts pending</b>: {drafts}\n"
        "<b>Projects</b>: {projects}"
    ),
    "status.running": "running on <b>{project}</b>",
    "status.idle": "idle",
    "yes": "yes",
    "no": "no",
    "projects.list": "<b>Projects</b>\n{lines}",
    "projects.line": (
        "- <b>{name}</b> (<code>{aliases}</code>): {chats} chats, <code>{repo}</code>"
    ),
    "chats.usage": "Usage: <code>/chats name</code>, part of a chat or person name.",
    "chats.asked": "Looking for chats matching <b>{query}</b>.",
    "chats.none": "No chats match `{query}`.",
    "chats.result": "**Chats** matching `{query}`:\n{lines}",
    "chats.line": "- {name} `{id}` ({kind})",
    "command.projects": "Configured projects",
    "command.chats": "Find chat IDs by name",
    "pending.none": "Nothing pending.",
    "draft": "<b>Draft</b> <code>{key}</code>\n\n{text}",
    "stop.done": "<b>Stop</b>\n{outcome} Cancelled {cancelled} queued.",
    "stop.killed": "Stopped the running worker.",
    "stop.idle": "No worker was running.",
    "pause.done": (
        "<b>Paused</b>\nNew work is held. The current task finishes. "
        "/resume releases it."
    ),
    "resume.done": "<b>Resumed</b>\nReleased {released} held task(s).",
    "approval.sending": "Sending",
    "approval.cancelled": "Cancelled",
    "approval.handled": "Already handled",
    "plan.head": (
        "<b>Plan</b> for <b>{project}</b>. A team request, nothing has been done yet."
    ),
    "plan.started": "Plan approved, starting",
    "plan.skipped": "Plan skipped",
    "button.run": "Run it",
    "button.skip": "Skip",
    "button.send": "Send",
    "button.cancel": "Cancel",
    "button.stop": "Stop",
    "button.pause": "Pause",
    "model.pick": "Choose the model for new tasks",
    "model.chosen": "Model: {name}",
    "command.model": "Choose the AI model",
    "button.resume": "Resume",
    "command.status": "Worker, queue and drafts",
    "command.pending": "Drafts waiting for your approval",
    "command.stop": "Kill the running worker, cancel the queue",
    "command.pause": "Hold new work",
    "command.resume": "Release held work",
    "command.new": "Start a fresh conversation (forget the thread)",
    "command.compact": "Summarise the conversation and continue from the summary",
    "compact.none": "No conversation to compact.",
    "compact.start": "Compacting the <b>{project}</b> conversation...",
    "command.clear": "Stop work and start a fresh conversation",
    "chat.new": "Fresh conversation for <b>{project}</b>. {note}",
    "chat.had": "Dropped a thread of {runs} message(s).",
    "chat.stack": "Cleared {count} stacked message(s).",
    "chat.none": "There was no thread to drop.",
    "chat.cleared": "<b>Clear</b>: {outcome} Cancelled {cancelled} queued. Fresh start.",
    "command.help": "How to command Ghost",
    "voice.too_long": "That voice note is too long. Keep it under 2 minutes.",
    "voice.low_memory": "Not enough free memory to transcribe. Send text.",
    "voice.empty": "I could not make out any words. Try again or send text.",
    "voice.heard": "<b>Heard</b>: <i>{heard}</i>{tag}",
    "stack.combined": (
        "The owner sent several messages while earlier work was running. "
        "Handle them together, in order:\n{texts}"
    ),
    "stack.queued": "Queued ({count}) · /send to run now",
    "send.empty": "Nothing is stacked.",
    "command.send": "Run the stacked messages now, stopping the current task",
    "voice.caution": (
        "[voice command, machine transcript in English, may contain errors; "
        "act only if the meaning is clear and safe, otherwise report what you heard] "
        "{text}"
    ),
    "item.voice_too_long": "[voice note longer than 2 minutes, not transcribed]",
    "item.voice_low_memory": "[voice note not transcribed: low memory on the PC]",
    "item.voice_failed": "[voice note, transcription failed]",
    "item.voice_uzbek": (
        "[voice note, machine transcript in Uzbek, may contain errors] {text}"
    ),
    "seen": "**Spotted** in **{project}** ({count}):\n{lines}\n{state}",
    "seen.line": "- {sender}: {text}",
    "seen.more": "- and {count} more",
    "seen.starting": "Starting now.",
    "seen.queued": "Queued behind the running task.",
    "seen.paused": "Held, Ghost is paused. /resume releases it.",
    "worker.failed": "**Worker crashed** on {name}: {error}",
    "worker.timeout": "The worker ran out of time (3 hours) and was stopped.",
    "worker.empty": "The worker returned no output.",
    "report.line": "{report}",
    "approver.sent": "Sent {key} to the approver.",
}
