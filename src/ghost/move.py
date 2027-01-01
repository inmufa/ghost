"""Move the serving copy of Ghost to the owner's server, or back to this Mac.

Run on the Mac, from a terminal, never from inside a task:
    python -m ghost.move prepare   code, dependencies and screens on the server
    python -m ghost.move switch    the server serves from now on
    python -m ghost.move back      the Mac serves again

One bot token means one running copy: a side starts only after the other is
seen stopped.
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ghost import accounts, relocate, service
from ghost.paths import StatePaths
from ghost.settings import CONFIG_DIR, ROOT, get_settings

CODE = "/srv/ghost"
HOME = "/home/ghost"
PORT = 8907
TUNNEL_PORT = 8765
NGINX = "/etc/nginx/sites-enabled/ghost.inmufa.com.conf"
UNIT = "ghost-bot.service"
PYTHON = f"{HOME}/.local/share/ghost/venv/bin/python"
SERVED = f"{HOME}/.local/state/ghost.served"
AGENTS = (service.LABEL, service.TUNNEL, "com.ghost.watcher")
TRIES = 20


class StopError(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)  # noqa: T201


def run(command: list[str], *, check: bool = True, **more: object) -> str:
    done = subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, check=False, timeout=900, **more
    )
    if check and done.returncode:
        msg = f"{' '.join(command[:4])} failed: {done.stderr.strip()[-600:]}"
        raise StopError(msg)
    return done.stdout.strip()


class Server:
    def __init__(self, address: str) -> None:
        self.address = address
        self.root = f"root@{address.rpartition('@')[2]}"

    def sh(self, command: str, *, check: bool = True, root: bool = False) -> str:
        who = self.root if root else self.address
        shell = f"bash -lc {shlex.quote(command)}"
        options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]
        return run(["ssh", *options, who, shell], check=check)

    def send(self, source: Path, target: str) -> None:
        run(["scp", "-q", "-r", "-p", str(source), f"{self.address}:{target}"])

    def fetch(self, source: str, target: Path) -> None:
        run(["scp", "-q", "-r", "-p", f"{self.address}:{source}", str(target)])

    def running(self) -> bool:
        """Anything but a clear `inactive` or `failed` counts as running."""
        state = self.sh(f"systemctl --user is-active {UNIT}", check=False)
        return state not in {"inactive", "failed"}


def folders() -> dict[str, str]:
    """This Mac's folders and where they are on the server."""
    return {str(ROOT): CODE, str(Path.home()): HOME}


def prepare(server: Server) -> None:
    """Committed code, dependencies, screens and the service; nothing starts."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    say("Server: keeping a copy of the code that is there")
    server.sh(
        f"mkdir -p ~/backups && tar -C {CODE} --exclude=node_modules "
        f"-czf ~/backups/code-{stamp}.tar.gz ."
    )
    branch = run(["git", "-C", str(ROOT), "branch", "--show-current"])
    say(f"Server: copying the committed code of {branch}")
    with tempfile.TemporaryDirectory() as folder:
        bundle = Path(folder) / "ghost.bundle"
        run(["git", "-C", str(ROOT), "bundle", "create", str(bundle), branch])
        server.send(bundle, "/home/ghost/backups/ghost.bundle")
    server.sh(
        f'cd {CODE} && test -z "$(git status --porcelain)" '
        f"&& git fetch -q ~/backups/ghost.bundle {shlex.quote(branch)} "
        f"&& git checkout -q -B {shlex.quote(branch)} FETCH_HEAD"
    )
    say("Server: dependencies and screens")
    server.sh(
        f"cd {CODE} && UV_PROJECT_ENVIRONMENT=~/.local/share/ghost/venv "
        "uv sync -q --frozen && (cd mini-app && npm ci --silent && npm run --silent build >/dev/null) "
        f"&& ln -sfn {Path(PYTHON).parent}/ghost ~/.local/bin/ghost"
    )
    say("Server: speech recognition and the service (left off)")
    server.sh(f"bash {CODE}/deploy/asr.sh")
    server.sh(
        f"mkdir -p ~/.config/systemd/user && cp {CODE}/systemd/{UNIT} "
        "~/.config/systemd/user/ && systemctl --user daemon-reload"
    )


def _agents_on() -> list[str]:
    return [label for label in AGENTS if (service.AGENTS / f"{label}.plist").exists()]


def _launchctl(*words: str) -> None:
    run(["launchctl", *words], check=False)


def stop_mac() -> None:
    domain = f"gui/{os.getuid()}"
    for label in _agents_on():
        # Disabled first, or the next login would start a second copy.
        _launchctl("disable", f"{domain}/{label}")
        _launchctl("bootout", f"{domain}/{label}")
    for _ in range(TRIES):
        if not run(["pgrep", "-f", "--", "-m ghost\\.(bot|watcher)$"], check=False):
            return
        time.sleep(1)
    msg = "the Mac copy is still running"
    raise StopError(msg)


def start_mac() -> None:
    domain = f"gui/{os.getuid()}"
    for label in _agents_on():
        _launchctl("enable", f"{domain}/{label}")
        _launchctl("bootout", f"{domain}/{label}")
        plist = service.AGENTS / f"{label}.plist"
        run(["launchctl", "bootstrap", domain, str(plist)])


def busy(paths: StatePaths) -> list[str]:
    return sorted(file.name for file in paths.runs_active.glob("*.json"))


def _answers(server: Server, url: str, *, there: bool) -> bool:
    command = f"curl -s -o /dev/null -w '%{{http_code}}' --max-time 10 {url}"
    for _ in range(TRIES):
        code = (
            server.sh(command, check=False)
            if there
            else run(["bash", "-c", command], check=False)
        )
        if code == "200":
            return True
        time.sleep(2)
    return False


def point_nginx(server: Server, port: int) -> None:
    """Send the address to `port`; a configuration nginx refuses is put back."""
    server.sh(
        f"set -e; cp -L {NGINX} /root/ghost-nginx.before; "
        f"sed -i -E 's#(proxy_pass http://127\\.0\\.0\\.1:)[0-9]+;#\\1{port};#' {NGINX}; "
        f"nginx -t -q || {{ cp /root/ghost-nginx.before $(readlink -f {NGINX}); exit 1; }}; "
        "systemctl reload nginx",
        root=True,
    )


def check_ready(server: Server, paths: StatePaths, account: str) -> None:
    if active := busy(paths):
        msg = f"{len(active)} task run(s) still working; wait for them, then run again"
        raise StopError(msg)
    if server.running():
        msg = "the server copy already runs"
        raise StopError(msg)
    status = server.sh("claude auth status", check=False)
    if '"loggedIn": true' not in status:
        msg = "Claude is not signed in on the server"
        raise StopError(msg)
    server.sh("true", root=True)
    if not (CONFIG_DIR / "bot.env").exists():
        msg = "bot.env is missing"
        raise StopError(msg)
    say(f"Ready: chats of the account '{account}' move")


def _server_env(account: str) -> str:
    chosen = json.dumps({account: f"{HOME}/.claude"})
    return f"APP_PORT={PORT}\nACCOUNTS='{chosen}'\n"


def _carry_over(server: Server, account: str) -> None:
    settings = get_settings()
    paths = StatePaths(settings.STATE_DIR)
    mapping = relocate.Mapping(folders())
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "packed"
        taken = relocate.pack(paths, settings.ACCOUNTS[account], out, account, mapping)
        say(f"Copying the state and {len(taken)} chats")
        server.sh("rm -rf ~/backups/packed && umask 077 && mkdir -p ~/backups")
        server.send(out, f"{HOME}/backups/packed")
        env = Path(folder) / "server.env"
        env.write_text(_server_env(account))
        server.sh("umask 077 && mkdir -p ~/.config/ghost ~/tasks")
        server.send(env, f"{HOME}/.config/ghost/server.env")
        server.send(CONFIG_DIR / "bot.env", f"{HOME}/.config/ghost/bot.env")
    server.sh("chmod 600 ~/.config/ghost/bot.env ~/.config/ghost/server.env")
    server.sh(
        f"set -a; . ~/.config/ghost/server.env; cd {CODE} && "
        f"{PYTHON} -m ghost.relocate unpack ~/backups/packed --account {account} "
        "&& rm -rf ~/backups/packed"
    )


def _hand_over(server: Server, paths: StatePaths, account: str) -> None:
    """With the Mac stopped: the state goes, and the server copy starts."""
    stop_mac()
    if busy(paths):
        msg = "a task run started meanwhile"
        raise StopError(msg)
    _carry_over(server, account)


def _serve(server: Server, url: str) -> None:
    say("Server: starting")
    server.sh(f"touch {SERVED} && systemctl --user enable --now -q {UNIT}")
    if not _answers(server, f"http://127.0.0.1:{PORT}/", there=True):
        msg = "the server copy does not answer"
        raise StopError(msg)
    say("Server: pointing nginx at it")
    point_nginx(server, PORT)
    log = server.sh(f"journalctl --user -u {UNIT} --since -2min --no-pager")
    if "Conflict" in log or "Traceback" in log or not server.running():
        msg = f"the server log shows trouble (journalctl --user -u {UNIT})"
        raise StopError(msg)
    if not _answers(server, url, there=False):
        msg = "the public address does not answer"
        raise StopError(msg)


def switch(server: Server) -> None:
    settings = get_settings()
    paths = StatePaths(settings.STATE_DIR)
    account = accounts.active(paths, settings.ACCOUNTS)
    check_ready(server, paths, account)
    prepare(server)
    say("Mac: stopping")
    started = False
    try:
        _hand_over(server, paths, account)
        started = True
        _serve(server, settings.APP_URL)
    except (StopError, subprocess.TimeoutExpired, OSError) as error:
        say(f"Not switched: {error}. Going back to the Mac.")
        # Before the server was started the Mac's state is still the only one.
        if started:
            back(server)
        else:
            start_mac()
        raise SystemExit(1) from error
    say("Done. The server serves Ghost now; the Mac copy is off.")


def _bring_home(server: Server) -> None:
    """What was said and done on the server comes back with the serving copy."""
    settings = get_settings()
    account = accounts.active(StatePaths(settings.STATE_DIR), settings.ACCOUNTS)
    reverse = " ".join(
        f"--map {shlex.quote(f'{there}={here}')}" for here, there in folders().items()
    )
    server.sh(
        f"set -a; . ~/.config/ghost/server.env; cd {CODE} && rm -rf ~/backups/home "
        f"&& umask 077 && {PYTHON} -m ghost.relocate pack ~/backups/home "
        f"--account {account} {reverse}"
    )
    with tempfile.TemporaryDirectory() as folder:
        server.fetch(f"{HOME}/backups/home", Path(folder) / "packed")
        kept = relocate.unpack(
            Path(folder) / "packed",
            settings.STATE_DIR,
            settings.ACCOUNTS[account],
        )
    say(f"Mac: state brought back; the earlier one is in {kept}")
    server.sh(f"rm -rf ~/backups/home {SERVED}")
    _fetch_work(server)


def _fetch_work(server: Server) -> None:
    """Commits that tasks made in Ghost's own code on the server."""
    head = server.sh(f"git -C {CODE} rev-parse HEAD")
    known = ["git", "-C", str(ROOT), "cat-file", "-e", f"{head}^{{commit}}"]
    if subprocess.run(known, capture_output=True, check=False).returncode == 0:  # noqa: S603
        return
    branch = f"server-{time.strftime('%Y%m%d-%H%M%S')}"
    source = f"{server.address}:{CODE}"
    run(["git", "-C", str(ROOT), "fetch", "-q", source, f"HEAD:{branch}"])
    say(f"Mac: commits made on the server are in the branch {branch}")


def back(server: Server, *, server_is_off: bool = False) -> None:
    served = False
    if not server_is_off:
        say("Server: stopping")
        server.sh(f"systemctl --user disable --now -q {UNIT}", check=False)
        if server.running():
            msg = "cannot see the server copy stopped; the Mac stays off"
            raise StopError(msg)
        served = server.sh(f"test -e {SERVED} && echo yes", check=False) == "yes"
        point_nginx(server, TUNNEL_PORT)
    if served:
        _bring_home(server)
    say("Mac: starting")
    start_mac()
    if not _answers(server, get_settings().APP_URL, there=False):
        say("The Mac copy runs, but the public address does not answer yet.")
        return
    say("Done. The Mac serves Ghost again.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "switch", "back"])
    parser.add_argument(
        "--server-is-off",
        action="store_true",
        help="back: the server is switched off or gone, so do not ask it",
    )
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("This runs on the Mac.")
    server = Server(get_settings().TUNNEL_SERVER)
    try:
        if args.step == "prepare":
            prepare(server)
        elif args.step == "switch":
            switch(server)
        else:
            back(server, server_is_off=args.server_is_off)
    except StopError as error:
        sys.exit(f"Stopped: {error}")


if __name__ == "__main__":
    main()
