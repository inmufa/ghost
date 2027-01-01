TEXTS = {
    "command.doctor": "Check Ghost's own health",
    "command.usage": "Limits, tokens and last runs",
    "usage.none": "No usage recorded yet.",
    "usage.head": "**Usage** (runs / tokens in / out / cached / cost)\n{lines}",
    "usage.line": "- {label}: {runs} / {tin} / {tout} / {cached} / ${cost}",
    "limits.head": "**Claude limits**\n{lines}",
    "limits.line": "- {label}: {pct}% used, resets {at} (in {left})",
    "limits.five": "5h {pct}%",
    "limits.week": "w {pct}%",
    "limits.ctx": "ctx {pct}%",
    "limits.resets": "resets {at}",
    "limits.five_hour": "5h session",
    "limits.seven_day": "weekly",
    "limits.idle": "- {label}: no active window / no data",
    "limits.none": "Claude limits: no data yet (no active window).",
    "usage.today": "last 24h",
    "usage.week": "last 7 days",
    "command.tasks": "Task ledger",
    "doctor.head": "**Doctor**: {failed} problem(s)\n{lines}",
    "doctor.line": "{mark} {label} {detail}",
    "doctor.pass": "ok",
    "doctor.fail": "FAIL",
    "doctor.allowlist": "allowlist",
    "doctor.bot_token_mode": "bot token file is private",
    "doctor.session_mode": "telegram session is private",
    "doctor.token_modes": "project token files are private",
    "doctor.projects_file": "projects file",
    "doctor.alias_clashes": "alias clashes",
    "doctor.repo_folders": "repo folders exist",
    "doctor.heartbeat": "watcher heartbeat",
    "doctor.binary.claude": "claude binary",
    "doctor.binary.glab": "glab binary",
    "doctor.binary.gh": "gh binary",
    "doctor.binary.git": "git binary",
    "tunnel.port_taken": (
        "ghost.inmufa.com cannot reach this Mac: another program on the server uses "
        "the port. I keep trying."
    ),
    "tunnel.refused": (
        "ghost.inmufa.com cannot reach this Mac: the server refused this Mac's key. "
        "I keep trying."
    ),
    "tunnel.stranger": (
        "ghost.inmufa.com cannot reach this Mac: the server shows another identity "
        "than before, so I do not connect to it."
    ),
    "log.none": "No runs recorded yet.",
    "log.head": "**Last runs**\n{lines}",
    "log.line": "- {when} **{project}** {kind}, {seconds}s, {tokens} tokens, {outcome}",
    "outcome.ok": "done",
    "outcome.timeout": "timed out",
    "outcome.empty": "no output",
    "outcome.crashed": "crashed",
    "outcome.plan": "plan ready",
    "command.venice": "Ask an uncensored model on Venice AI",
    "venice.usage": (
        "Usage: <code>/venice your question</code>. It remembers the last messages; "
        "<code>/venice new</code> starts over."
    ),
    "venice.new": "Fresh Venice conversation.",
    "venice.no_key": (
        "There is no Venice key yet. Create one at venice.ai/settings/api, then run "
        "<code>ghost venice</code> in the terminal and paste it there; it stays hidden."
    ),
    "venice.key": (
        "Venice did not accept the key. Run <code>ghost venice</code> in the "
        "terminal to enter a new one."
    ),
    "venice.credit": "The Venice account has no credit left.",
    "venice.busy": "Venice is limiting requests right now. Try again in a minute.",
    "venice.empty": "Venice returned an empty answer. Try again.",
    "venice.failed": "Venice did not answer. Try again in a minute.",
    "command.login": "Sign Ghost's browser in to a site",
    "button.back": "⌫",
    "login.usage": "Usage: <code>/login hh</code>",
    "login.no_email": (
        "Set <code>SIGN_IN_EMAIL</code> in <code>~/.config/ghost/bot.env</code> first."
    ),
    "login.asking": "Asking hh.uz to email a code. About 15 seconds.",
    "login.code": "Tap the code from the hh.uz email.\n\n{dots}",
    "login.checking": "Signing in.",
    "login.done": "Signed in to hh.uz. Tasks can use it now.",
    "login.already": "Already signed in to hh.uz.",
    "login.wrong": "hh.uz did not accept the code. Send <code>/login hh</code> again.",
    "login.cancelled": "Sign-in stopped. Nothing changed.",
    "login.busy": "The browser is busy with another job. Try again in a minute.",
    "login.old": "This sign-in is over. Send /login hh again.",
    "login.changed": (
        "hh.uz showed a different page than usual, maybe a check. Run "
        "<code>ghost web login hh</code> on the computer."
    ),
}
