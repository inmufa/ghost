"""Your saved Claude Code sessions, one per task. Without a command: pick and open one."""

import argparse
import getpass
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from ghost import (
    accounts,
    adopt,
    chat,
    chat_commands,
    closing,
    control,
    inbox,
    ledger,
    menu,
    picker,
    policy,
    private,
    pushes,
    reminders,
    runner,
    saved,
    service,
    slots,
    suggestions,
    talk,
    tg_bridge,
    topic_cleanup,
    transcripts,
    venice,
)
from ghost.app.access import web_login
from ghost.bot.topics import link
from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import CONFIG_DIR, BotSettings, Settings

HOME = str(Path.home())
POLL = 1.0
RECENT = 10
RUNNING = {"queued", "running"}
FAILED = {"failed", "crashed", "timeout", "empty", "limit", "cancelled"}


class CliError(ValueError):
    pass


class App:
    def __init__(self) -> None:
        self.settings = Settings()
        self.paths = StatePaths(self.settings.STATE_DIR)
        self.paths.ensure()
        self.projects = load_projects(self.settings.projects_file)
        for project in self.projects.values():
            saved.ensure(self.paths, project)
        self.account = accounts.active(self.paths, self.settings.ACCOUNTS)
        self.config_dir = self.settings.ACCOUNTS[self.account]

    @property
    def env(self) -> dict[str, str]:
        return {**accounts.clean(dict(os.environ)), **accounts.env(self.config_dir)}

    def get(self, name: str) -> saved.Saved:
        if name == saved.GENERAL:
            return saved.router()
        tasks = saved.load(self.paths)
        for project in self.projects.values():
            if name in project.aliases:
                name = project.name
        if name not in tasks:
            msg = f"no task '{name}'. Known: {', '.join(tasks)}. Create it: ghost new"
            raise CliError(msg)
        return tasks[name]

    def session(self, slug: str) -> str:
        return chat.session(self.paths, slug, self.account)

    def window(self, slug: str) -> dict | None:
        return transcripts.open_window(
            self.settings.CLAUDE_BIN, self.env, self.session(slug)
        )


def _state(app: App, slug: str, running: dict) -> str:
    if slug in running:
        return "running"
    entry = chat.entry(app.paths, slug)
    return transcripts.ago(entry["last_at"]) if entry.get("last_at") else "not used yet"


def _line(app: App, item: saved.Saved, running: dict) -> str:
    where = item.repo.replace(HOME, "~")
    state = _state(app, item.slug, running)
    return f"{item.slug} | {item.title} | {item.kind} | {state} | {where}"


def cmd_new(app: App, args: argparse.Namespace) -> int:
    item = saved.create(
        app.paths,
        args.task,
        title=args.title or "",
        kind=args.kind or ("code" if args.dir else "general"),
        repo=args.dir or "",
        separate=args.separate,
        make_folder=args.new_folder,
    )
    print("created: " + _line(app, item, {}))
    return 0


def cmd_adopt(app: App, args: argparse.Namespace) -> int:
    item = adopt.adopt(
        app.paths,
        app.config_dir,
        app.account,
        args.session,
        slug=args.task or "",
        title=args.title or "",
    )
    print("adopted: " + _line(app, item, {}))
    return 0


def _may_push(args: argparse.Namespace) -> bool:
    """Inside a Ghost run, pushing needs the owner's own words in that request."""
    if not args.allow_push:
        return False
    if os.environ.get(tg_bridge.KIND_ENV) and not os.environ.get(pushes.ENV):
        msg = "the owner did not ask for a push in this message; ask them first"
        raise CliError(msg)
    return True


def _wait(app: App, key: str) -> int:
    while (task := ledger.get(app.paths, key)) and task.status in RUNNING:
        scoped = app.paths.at(slots.name_of(task.project))
        if task.status == "running" and not runner.is_busy(scoped):
            break
        time.sleep(POLL)
    report = app.paths.reports / f"{key}.txt"
    print(report.read_text() if report.exists() else "no answer")
    return 1 if task and task.status in FAILED else 0


def cmd_run(app: App, args: argparse.Namespace) -> int:
    item = app.get(args.task)
    if item.slug == saved.GENERAL:
        msg = "requests go to a task, not to the main chat"
        raise CliError(msg)
    text = " ".join(args.prompt) or sys.stdin.read()
    if not text.strip():
        msg = "empty request"
        raise CliError(msg)
    scoped = slots.scoped(app.paths, item.slug)
    allow_push = _may_push(args)
    entry = {"text": text, "project": item.slug}
    key = "" if allow_push else inbox.offer(scoped, entry)
    if key:
        print(f"added to the running work of {item.slug}")
    else:
        payload = {"source": "cli", "kind": "owner", "text": text}
        if args.level:
            payload["level"] = args.level
        if allow_push:
            payload["allow_push"] = True
        key = runner.launch(app.paths, payload, item.slug).stem
        print(f"started: {item.slug} {link(app.paths, item.slug)}".strip())
    talk.add(app.paths, item.slug, "me", text)
    return _wait(app, key) if args.wait else 0


def cmd_suggest(app: App, args: argparse.Namespace) -> int:
    item = app.get(args.task)
    text = " ".join(args.prompt) or sys.stdin.read()
    if item.slug == saved.GENERAL or not text.strip():
        msg = "a suggestion needs a task and a text"
        raise CliError(msg)
    payload = {"source": "bot", "kind": "owner", "text": text}
    if args.level:
        payload["level"] = args.level
    if _may_push(args):
        payload["allow_push"] = True
    saved.reopen(app.paths, item.slug)
    suggestions.put(app.paths, item.slug, payload)
    print(f"suggested: {item.slug} {link(app.paths, item.slug)}".strip())
    return 0


def cmd_rename(app: App, args: argparse.Namespace) -> int:
    item = app.get(args.task)
    if item.slug == saved.GENERAL:
        msg = "the main chat keeps its name"
        raise CliError(msg)
    title = " ".join(args.title)
    saved.update(app.paths, item.slug, title=title, renamed=True)
    print(f"renamed: {item.slug} | {title}")
    return 0


def cmd_ls(app: App, args: argparse.Namespace) -> int:
    running = slots.running(app.paths)
    tasks = [i for i in saved.load(app.paths).values() if args.all or not i.archived]
    print("task | title | kind | last used | folder")
    for item in tasks:
        print(_line(app, item, running))
    return 0


def cmd_show(app: App, args: argparse.Namespace) -> int:
    item = app.get(args.task)
    print(_line(app, item, slots.running(app.paths)))
    print(f"session {app.session(item.slug) or 'not started'}")
    if history := chat.entry(app.paths, item.slug).get("history"):
        print(f"\nlast request: {history[-1]['ask']}\n\n{history[-1]['answer']}")
    for row in talk.last(app.paths, item.slug, args.last) if args.last else []:
        who = "owner" if row["from"] == "me" else "task"
        at = reminders.when({"due": row["at"]})
        print(f"\n[{at}] {who}: {private.cover(row['text'])}")
    return 0


def cmd_stop(app: App, args: argparse.Namespace) -> int:
    done = control.stop(slots.scoped(app.paths, app.get(args.task).slug))
    print("stopping" if done.killed else "it is not working right now")
    return 0


def cmd_archive(app: App, args: argparse.Namespace) -> int:
    item = app.get(args.task)
    if args.undo:
        saved.reopen(app.paths, item.slug)
        print("restored")
    else:
        closing.close(app.paths, item.slug)
        print("archived; its topic is removed, the session itself is kept")
    return 0


def _launch(app: App, session: str, folder: str, *extra: str) -> int:
    """The full Claude Code on this session, until the owner leaves it."""
    exists = transcripts.find(app.config_dir, session)
    resume = "--resume" if exists else "--session-id"
    command = [app.settings.CLAUDE_BIN, *extra, resume, session]
    return subprocess.run(command, check=False, env=app.env, cwd=folder).returncode


def _open(app: App, item: saved.Saved, *, phone: bool = False) -> int:
    if runner.is_busy(slots.scoped(app.paths, item.slug)):
        msg = f"{item.title} is working right now; wait, or: ghost stop {item.slug}"
        raise CliError(msg)
    if app.window(item.slug):
        msg = f"{item.title} is already open"
        raise CliError(msg)
    session = app.session(item.slug) or chat.begin(app.paths, item.slug, app.account)
    extra = ["--bg", f"--remote-control={item.title}"] if phone else []
    return _launch(app, session, item.repo, *extra)


def cmd_open(app: App, args: argparse.Namespace) -> int:
    return _open(app, app.get(args.task), phone=args.phone)


def _rows(app: App, others: list[transcripts.Transcript]) -> list[picker.Row]:
    running = slots.running(app.paths)
    tasks = [i for i in saved.load(app.paths).values() if not i.archived]
    tasks.sort(
        key=lambda i: chat.entry(app.paths, i.slug).get("last_at", 0), reverse=True
    )
    rows = [
        picker.Row(
            item.slug,
            item.title,
            _state(app, item.slug, running),
            item.repo.replace(HOME, "~"),
        )
        for item in (saved.router(), *tasks)
    ]
    if others:
        rows.append(picker.Row("", "Other recent sessions", head=True))
    return rows + [
        picker.Row(
            o.session, o.title, transcripts.ago(o.used), o.cwd.replace(HOME, "~")
        )
        for o in others
    ]


def _open_choice(
    app: App, key: str, name: str, others: list[transcripts.Transcript]
) -> None:
    other = next((o for o in others if o.session == key), None)
    if name:
        _open(app, saved.create(app.paths, name, title=name, separate=True))
    elif other is None:
        _open(app, app.get(key))
    elif transcripts.open_window(app.settings.CLAUDE_BIN, app.env, key):
        msg = f"{other.title} is already open"
        raise CliError(msg)
    else:
        _launch(app, key, other.cwd)


def browse(app: App) -> int:
    """The list of sessions; it comes back after each one is closed."""
    while True:
        others = transcripts.recent(app.config_dir, RECENT, chat.session_ids(app.paths))
        key, name = picker.pick(_rows(app, others))
        if not key and not name:
            return 0
        try:
            _open_choice(app, key, name, others)
        except ValueError as error:
            input(f"{error}\nPress Enter to go back.")


def cmd_close(app: App, args: argparse.Namespace) -> int:
    window = app.window(app.get(args.task).slug)
    if not window:
        print("it is not open")
        return 0
    if window.get("kind") != "background":
        msg = "it is open in a terminal window; close it there with /exit"
        raise CliError(msg)
    command = [app.settings.CLAUDE_BIN, "stop", window["id"]]
    return subprocess.run(command, check=False, env=app.env).returncode


def cmd_sessions(app: App, args: argparse.Namespace) -> int:
    """Sessions that belong to no task yet."""
    known = chat.session_ids(app.paths)
    for item in transcripts.recent(app.config_dir, args.count, known):
        where = item.cwd.replace(HOME, "~")
        print(f"{item.session} | {item.title} | {where} | {transcripts.ago(item.used)}")
    return 0


def cmd_limits(app: App, _args: argparse.Namespace) -> int:
    usage = accounts.active_usage(app.paths, app.settings.ACCOUNTS)
    for name, label in (("five_hour", "5h"), ("seven_day", "week")):
        window = usage.get(name)
        if not window:
            print(f"{label}: no data")
            continue
        at = datetime.fromtimestamp(window["resets_at"], UTC).astimezone()
        print(f"{label}: {window['pct']:.0f}%, resets {at:%a %H:%M}")
    model, effort = policy.pick("hard", usage)
    print(f"hard work uses {model}/{effort}, parallel tasks {policy.parallel(usage)}")
    return 0


def cmd_account(app: App, args: argparse.Namespace) -> int:
    if args.name:
        if args.name not in app.settings.ACCOUNTS:
            msg = f"accounts: {', '.join(app.settings.ACCOUNTS)}"
            raise CliError(msg)
        accounts.choose(app.paths, args.name)
    print(accounts.active(app.paths, app.settings.ACCOUNTS))
    return 0


def cmd_setup(_app: App, _args: argparse.Namespace) -> int:
    """Ask for the bot token without showing it, check it, keep it private."""
    token = getpass.getpass("Bot token from @BotFather (hidden): ").strip()
    try:
        url = f"https://api.telegram.org/bot{token}/getMe"
        with urllib.request.urlopen(url, timeout=15) as response:
            name = json.load(response)["result"]["username"]
    except (urllib.error.URLError, ValueError, KeyError) as error:
        msg = "Telegram did not accept this token"
        raise CliError(msg) from error
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    target = CONFIG_DIR / "bot.env"
    target.touch(mode=0o600)
    target.chmod(0o600)
    rest = [r for r in target.read_text().splitlines() if not r.startswith("BOT_TOKEN")]
    target.write_text("\n".join([*rest, f"BOT_TOKEN={token}"]) + "\n")
    print(f"saved for @{name}. Next: ghost install")
    return 0


def cmd_web_login(app: App, _args: argparse.Namespace) -> int:
    print(web_login.ask(app.settings, app.paths))
    return 0


def cmd_venice(app: App, _args: argparse.Namespace) -> int:
    """Ask for the Venice key without showing it, check it, keep it private."""
    key = getpass.getpass("Venice API key (hidden): ").strip()
    if not key:
        msg = "no key entered"
        raise CliError(msg)
    try:
        has_credit = venice.check(key, app.settings.VENICE_MODEL)
    except venice.VeniceError as error:
        refused = error.reason == "key"
        msg = "Venice did not accept this key" if refused else "Venice did not answer"
        raise CliError(msg) from error
    venice.save_key(app.settings.VENICE_KEY_FILE, key)
    print("saved" if has_credit else "saved, but the Venice account has no credit yet")
    return 0


def cmd_web(app: App, args: argparse.Namespace) -> int:
    from ghost import web  # noqa: PLC0415 - loading the browser slows other commands

    profile, folder = app.settings.WEB_PROFILE, app.settings.WEB_SCRIPTS
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if args.action == "login":
            web.sign_in(profile, args.target)
            print("saved; the sign-in stays in Ghost's own browser")
        elif args.action == "read":
            print(web.read(profile, args.target, links=args.links))
        elif args.action == "run":
            print(web.run(profile, folder, args.target, args.args))
        else:
            print("\n".join([f"scripts in {folder}", *web.scripts(folder)]))
    except web.BrowserError as error:
        raise CliError(str(error).splitlines()[0]) from error
    return 0


def cmd_install(_app: App, _args: argparse.Namespace) -> int:
    print(service.install())
    return 0


def cmd_tunnel(_app: App, args: argparse.Namespace) -> int:
    print(service.tunnel_on() if args.action == "on" else service.tunnel_off())
    return 0


def cmd_menu(_app: App, args: argparse.Namespace) -> int:
    print(menu.switch(BotSettings(), is_app=args.action == "app"))
    return 0


def cmd_topics(app: App, args: argparse.Namespace) -> int:
    print(topic_cleanup.run(BotSettings(), app.paths, delete=args.delete))
    return 0


def _task_commands(sub: argparse._SubParsersAction) -> None:
    new = sub.add_parser("new", help="create a task with its own session")
    new.set_defaults(func=cmd_new)
    new.add_argument("task")
    new.add_argument("--title")
    new.add_argument("--kind", choices=saved.KINDS)
    new.add_argument("--dir", help="project folder; default is ~/tasks/<task>")
    new.add_argument("--new-folder", action="store_true", help="make the --dir")
    new.add_argument("--separate", action="store_true", help="allow a look-alike")

    run = sub.add_parser("run", help="send a request to a task's session")
    run.set_defaults(func=cmd_run)
    run.add_argument("task")
    run.add_argument("prompt", nargs="*", help="read from stdin when missing")
    run.add_argument("--level", choices=policy.LEVELS)
    run.add_argument("--allow-push", action="store_true", help="the owner said yes")
    run.add_argument("--wait", action="store_true", help="print the answer here")

    suggest = sub.add_parser("suggest", help="propose a request with a Start button")
    suggest.set_defaults(func=cmd_suggest)
    suggest.add_argument("task")
    suggest.add_argument("prompt", nargs="*", help="read from stdin when missing")
    suggest.add_argument("--level", choices=policy.LEVELS)
    suggest.add_argument("--allow-push", action="store_true", help="the owner said yes")

    rename = sub.add_parser("rename", help="change a task's title and its topic")
    rename.set_defaults(func=cmd_rename)
    rename.add_argument("task")
    rename.add_argument("title", nargs="+")

    adopting = sub.add_parser("adopt", help="turn an existing session into a task")
    adopting.set_defaults(func=cmd_adopt)
    adopting.add_argument("session")
    adopting.add_argument("task", nargs="?")
    adopting.add_argument("--title")

    opening = sub.add_parser("open", help="open a task's session yourself")
    opening.set_defaults(func=cmd_open)
    opening.add_argument("task")
    opening.add_argument("--phone", action="store_true", help="in the Claude app")

    archive = sub.add_parser(
        "archive", help="hide a finished task and remove its topic"
    )
    archive.set_defaults(func=cmd_archive)
    archive.add_argument("task")
    archive.add_argument("--undo", action="store_true")

    for name, func, text in (
        ("show", cmd_show, "last request and answer"),
        ("stop", cmd_stop, "stop the current run"),
        ("close", cmd_close, "close a session opened with --phone"),
    ):
        command = sub.add_parser(name, help=text)
        command.set_defaults(func=func)
        command.add_argument("task")
        if name == "show":
            command.add_argument("--last", type=int, default=0, metavar="COUNT")


def _web_commands(sub: argparse._SubParsersAction) -> None:
    root = sub.add_parser("web", help="hidden browser with your sign-ins")
    root.set_defaults(func=cmd_web)
    actions = root.add_subparsers(dest="action", required=True)
    login = actions.add_parser("login", help="sign in once in a visible window")
    login.add_argument("target", help="hh, uzum or a web address")
    read = actions.add_parser("read", help="print the text of a page")
    read.add_argument("target")
    read.add_argument("--links", action="store_true", help="add the page's links")
    run = actions.add_parser("run", help="run a saved script")
    run.add_argument("target")
    run.add_argument("args", nargs="*")
    actions.add_parser("ls", help="list saved scripts")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="ghost", description=__doc__)
    sub = root.add_subparsers(dest="cmd")
    _task_commands(sub)
    _web_commands(sub)
    chat_commands.register(sub)
    listing = sub.add_parser("ls", help="list tasks")
    listing.set_defaults(func=cmd_ls)
    listing.add_argument("--all", action="store_true")
    others = sub.add_parser("sessions", help="recent sessions without a task")
    others.set_defaults(func=cmd_sessions)
    others.add_argument("--count", type=int, default=RECENT)
    account = sub.add_parser("account", help="show or switch the Claude account")
    account.set_defaults(func=cmd_account)
    account.add_argument("name", nargs="?")
    way = sub.add_parser("tunnel", help="the way from the server to the app")
    way.set_defaults(func=cmd_tunnel)
    way.add_argument("action", choices=("on", "off"))
    old = sub.add_parser("topics", help="list the old topics, or delete them")
    old.set_defaults(func=cmd_topics)
    old.add_argument("--delete", action="store_true")
    button = sub.add_parser("menu", help="what the bot's menu button opens")
    button.set_defaults(func=cmd_menu)
    button.add_argument("action", choices=("app", "reset"))
    for name, func, text in (
        ("limits", cmd_limits, "usage limits and what they allow"),
        ("setup", cmd_setup, "enter the Telegram bot token"),
        ("web-login", cmd_web_login, "set the login and password of the app"),
        ("venice", cmd_venice, "enter the Venice AI key for /venice"),
        ("install", cmd_install, "run the bot always, from login"),
    ):
        sub.add_parser(name, help=text).set_defaults(func=func)
    return root


def main() -> None:
    args = parser().parse_args()
    try:
        sys.exit(args.func(App(), args) if args.cmd else browse(App()))
    except ValueError as error:
        print(f"ghost: {error}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
