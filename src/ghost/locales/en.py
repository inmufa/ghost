TEXTS = {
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
    "draft": "<b>Draft</b> <code>{key}</code>\n\n{text}",
    "stop.done": "<b>Stop</b>\n{outcome} Cancelled {cancelled} queued.",
    "stop.killed": "The running task stops after its current command.",
    "stop.idle": "No worker was running.",
    "pause.done": (
        "<b>Paused</b>\nNew work is held. The current task finishes. "
        "Resume from /status."
    ),
    "resume.done": "<b>Resumed</b>\nReleased {released} held task(s).",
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
    "button.cancel": "Cancel",
    "button.stop": "Stop",
    "button.pause": "Pause",
    "model.chosen": "Model: {name}",
    "button.resume": "Resume",
    "compact.none": "No conversation to compact.",
    "compact.start": "Compacting the <b>{project}</b> conversation...",
    "stack.combined": (
        "The owner sent several messages while earlier work was running. "
        "Handle them together, in order:\n{texts}"
    ),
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
