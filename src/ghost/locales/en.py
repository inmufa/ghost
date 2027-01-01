TEXTS = {
    "help": (
        "<b>Ghost is online</b>\n\n"
        "Write here to start something new: Ghost picks or creates the task and "
        "its session. Every task has its own topic; write there to talk to that "
        "session directly. Text, voice and files all work.\n\n"
        "Projects: {projects}. Starting a message with a name skips the picking.\n"
        "While a task runs, new messages join it after the current command "
        "(marked with an eye).\n\n"
        "Inside a topic, /stop, /new and /compact act on that task.\n"
        "/close - finished: removes the topic, keeps the session\n"
        "/status - worker, drafts, pause\n"
        "/sessions - every task; take over a session from the terminal\n"
        "/queue - waiting messages, /send [project] - run them now\n"
        "/stop [project] - stop one session (or all) after its current command\n"
        "/new [project] - fresh conversation, /compact - shrink it\n"
        "/model - model and effort, /account - switch Claude account\n"
        "/usage - limits, tokens and last runs\n"
        "/tasks - task ledger, /retry id - run one again\n"
        "/pending - drafts waiting for your approval\n"
        "/chats name - find chat IDs by name\n"
        "/remind in 30m text - reminder, /intent - keyword watches\n"
        "/venice question - ask an uncensored model, /venice new - start over\n"
        "/login hh - sign Ghost's browser in to hh.uz\n"
        "/doctor - health check"
    ),
    "unknown": "Send text, a voice note or a file. /help lists the rest.",
    "unknown.command": "There is no {given}. Did you mean {close}?",
    "ack": "Got it{tag}.",
    "project.tag": " (<b>{project}</b>)",
    "status": (
        "<b>Sessions</b>: {worker}\n"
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
    "chats.usage": "Usage: <code>/chats name</code>, part of a chat or person name.",
    "chats.asked": "Looking for chats matching <b>{query}</b>.",
    "chats.none": "No chats match `{query}`.",
    "chats.result": "**Chats** matching `{query}`:\n{lines}",
    "chats.line": "- {name} `{id}` ({kind})",
    "command.chats": "Find chat IDs by name",
    "pending.none": "Nothing pending.",
    "draft": "<b>Draft</b> <code>{key}</code>\n\n{text}",
    "stop.done": "<b>Stop</b>\n{outcome} Cancelled {cancelled} queued.",
    "stop.killed": "The running task stops after its current command.",
    "stop.idle": "No worker was running.",
    "pause.done": (
        "<b>Paused</b>\nNew work is held. The current task finishes. "
        "Resume from /status."
    ),
    "resume.done": "<b>Resumed</b>\nReleased {released} held task(s).",
    "approval.sending": "Sending",
    "approval.cancelled": "Cancelled",
    "approval.handled": "Already handled",
    "plan.head": (
        "<b>Plan</b> for <b>{project}</b>. A team request, nothing has been done yet."
        "\n{lines}"
    ),
    "loop.crashed": (
        "<b>Ghost internal error</b> in {name}: {error}\n"
        "It restarts by itself; this needs a code fix."
    ),
    "plan.started": "Plan approved, starting",
    "plan.skipped": "Plan denied",
    "plan.discussing": "Looking at it. The buttons above stay until you decide.",
    "plan.discuss": (
        "Let's talk about this plan for {project} before anything runs. Do not "
        "change anything yet: give your honest view in a few lines (is it worth "
        "doing, what you would change, what is unclear) and ask what I want. I "
        "will say go or press the plan's button when I decide.\n\n"
        "Messages:\n{lines}\n\nPlan:\n{plan}"
    ),
    "button.run": "Accept and run",
    "button.skip": "Deny",
    "button.discuss": "Chat about it",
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
    "command.stop": "Stop after the current command, cancel the queue",
    "command.new": "Start a fresh conversation (forget the thread)",
    "command.compact": "Summarise the conversation and continue from the summary",
    "compact.none": "No conversation to compact.",
    "compact.start": "Compacting the <b>{project}</b> conversation...",
    "chat.new": "Fresh conversation for <b>{project}</b>. {note}",
    "chat.had": "Dropped a thread of {runs} message(s).",
    "chat.stack": "Cleared {count} stacked message(s).",
    "chat.none": "There was no thread to drop.",
    "command.help": "How to command Ghost",
    "voice.too_long": "That voice note is too long. Keep it under 2 minutes.",
    "voice.not_here": "Speech recognition is not set up on this computer. Send text.",
    "voice.low_memory": "Not enough free memory to transcribe. Send text.",
    "voice.empty": "I could not make out any words. Try again or send text.",
    "voice.heard": "<blockquote expandable>{heard}</blockquote>{tag}",
    "stack.combined": (
        "The owner sent several messages while earlier work was running. "
        "Handle them together, in order:\n{texts}"
    ),
    "stack.queued": "Queued ({count}) · /send runs it after the current command",
    "send.empty": "Nothing is stacked.",
    "command.send": "Run queued messages after the current command",
    "voice.caution": (
        "[voice command, machine transcript, may contain errors; "
        "act only if the meaning is clear and safe, otherwise ask what was meant; the transcript is "
        "shown above your answer, so never repeat it] "
        "{text}"
    ),
    "item.voice_too_long": "[voice note longer than 2 minutes, not transcribed]",
    "item.voice_low_memory": "[voice note not transcribed: low memory on the PC]",
    "item.voice_failed": "[voice note, transcription failed]",
    "item.voice_uzbek": (
        "[voice note, machine transcript in Uzbek, may contain errors] {text}"
    ),
    "seen.line": "- {sender}: {text}",
    "seen.more": "- and {count} more",
    "worker.failed": "**Worker crashed** on {name}: {error}",
    "worker.timeout": "The worker ran out of time (3 hours) and was stopped.",
    "worker.no_folder": (
        "This task's folder is not on this computer: {folder}. "
        "Nothing was run. Copy the project here, or run the task where it is."
    ),
    "worker.empty": "The worker returned no output.",
    "report.line": "{report}",
    "approver.sent": "Sent {key} to the approver.",
}
