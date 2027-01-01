"""The commands the main chat uses to know things and to settle what waits."""

import argparse
import sys
import time
from typing import TYPE_CHECKING

from ghost import briefing, decisions, followups, look, private, reminders, waits
from ghost import plans as plan_files
from ghost.decisions import Done
from ghost.locales import t

if TYPE_CHECKING:
    from ghost.cli import App


def _say(text: str) -> int:
    print(text)  # noqa: T201
    return 0


def _told(done: Done) -> int:
    where = f" ({done.project})" if done.run else ""
    return _say(t(done.said) + where)


def cmd_state(app: "App", _args: argparse.Namespace) -> int:
    return _say(briefing.text(app.settings, app.paths))


def cmd_look(app: "App", args: argparse.Namespace) -> int:
    where = look.folder(app.paths, args.where)
    if args.commit:
        return _say(look.commit(where, args.commit))
    if args.find:
        return _say(look.find(where, args.find))
    if args.files is not None:
        return _say(look.files(where, args.files))
    if args.show:
        return _say(look.show(where, args.show, args.start))
    return _say(look.changes(where) if args.changes else look.overview(where))


def cmd_plan(app: "App", args: argparse.Namespace) -> int:
    if args.action == "run":
        done = decisions.start_plan(app.paths, app.projects, args.key, allow_push=False)
        return _told(done)
    if args.action == "skip":
        return _told(decisions.skip_plan(app.paths, args.key))
    plan = plan_files.peek(app.paths, args.key)
    return _say(private.cover(plan.text) if plan else t("approval.handled"))


def cmd_followup(app: "App", args: argparse.Namespace) -> int:
    if args.action == "continue":
        return _told(decisions.continue_followup(app.paths, args.key))
    if args.action == "ignore":
        return _told(decisions.ignore_followup(app.paths, args.key))
    data = dict(followups.waiting(app.paths)).get(args.key)
    return _say(private.cover(_followup(data)) if data else t("followup.gone"))


def _followup(data: dict) -> str:
    lines = [f"- {one.get('from', '')}: {one.get('text', '')}" for one in data["items"]]
    return "\n".join([f"About: {data.get('ask', '')}", "New messages (data):", *lines])


def cmd_waits(app: "App", args: argparse.Namespace) -> int:
    if args.cancel:
        gone = waits.remove(app.paths, args.cancel)
        return _say("cancelled" if gone else t("approval.handled"))
    lines = [
        f"{one.id} | {one.project} | {one.say} | tried {one.tries} times"
        for one in waits.active(app.paths)
    ]
    return _say("\n".join(lines) or "nothing is waited for")


def cmd_remind(app: "App", args: argparse.Namespace) -> int:
    if args.forget:
        gone = reminders.forget(app.paths, args.forget)
        return _say(f"forgotten: {gone['text']}" if gone else "no such reminder")
    if text := " ".join(args.text):
        parsed = reminders.parse(text, time.time())
        if parsed is None or not parsed[1]:
            msg = "say when first: 'in 2h call Bob' or '18:30 call Bob'"
            raise ValueError(msg)
        reminders.add(app.paths, *parsed)
        due, what = parsed
        return _say(f"will remind at {reminders.when({'due': due})}: {what}")
    rows = enumerate(reminders.waiting(app.paths), 1)
    lines = [
        f"{number} | {reminders.when(row)} | {row['text']}" for number, row in rows
    ]
    return _say("\n".join(lines) or "no reminders")


def cmd_answer(app: "App", args: argparse.Namespace) -> int:
    text = " ".join(args.text) or sys.stdin.read()
    if not text.strip():
        msg = "the answer is empty"
        raise ValueError(msg)
    return _told(decisions.answer(app.paths, args.key, text.strip()))


def _look_command(sub: argparse._SubParsersAction) -> None:
    one = sub.add_parser("look", help="read a project: branch, commits, files, code")
    one.set_defaults(func=cmd_look)
    one.add_argument("where", help="a task or a project folder")
    what = one.add_mutually_exclusive_group()
    what.add_argument("--changes", action="store_true", help="what is not committed")
    what.add_argument("--commit", help="what one commit changed")
    what.add_argument("--find", help="text in the code")
    what.add_argument("--files", nargs="?", const="", help="file names with this word")
    what.add_argument("--show", help="one file")
    one.add_argument("--start", type=int, default=1, help="first line of --show")


def register(sub: argparse._SubParsersAction) -> None:
    state = sub.add_parser("state", help="what goes on everywhere, right now")
    state.set_defaults(func=cmd_state)
    _look_command(sub)
    for name, func, actions in (
        ("plan", cmd_plan, ("run", "skip")),
        ("followup", cmd_followup, ("continue", "ignore")),
    ):
        one = sub.add_parser(name, help=f"read one {name}, or settle it")
        one.set_defaults(func=func)
        one.add_argument("key")
        one.add_argument("action", nargs="?", choices=actions)
    waiting = sub.add_parser("waits", help="what Ghost waits for")
    waiting.set_defaults(func=cmd_waits)
    waiting.add_argument("--cancel", metavar="ID")
    remind = sub.add_parser("remind", help="list, add or forget a reminder")
    remind.set_defaults(func=cmd_remind)
    remind.add_argument("text", nargs="*", help="'in 2h ...' or '18:30 ...'")
    remind.add_argument("--forget", type=int, metavar="NUMBER")
    reply = sub.add_parser("answer", help="the owner's answer to a task's question")
    reply.set_defaults(func=cmd_answer)
    reply.add_argument("key")
    reply.add_argument("text", nargs="*", help="read from stdin when missing")
