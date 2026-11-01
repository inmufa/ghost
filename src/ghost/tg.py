"""CLI for workers: ghost.tg chats|history|search (read-only Telegram).

python -m ghost.tg chats <name part>
python -m ghost.tg history <chat id> [-n 30]
python -m ghost.tg search <chat id> <text> [-n 30]
"""

import argparse
import json
import sys

from ghost import tg_bridge
from ghost.paths import StatePaths
from ghost.settings import Settings


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="ghost.tg")
    sub = root.add_subparsers(dest="op", required=True)
    sub.add_parser("chats").add_argument("query", nargs="?", default="")
    history = sub.add_parser("history")
    history.add_argument("chat", type=int)
    history.add_argument("-n", type=int, default=tg_bridge.DEFAULT_LIMIT)
    search = sub.add_parser("search")
    search.add_argument("chat", type=int)
    search.add_argument("text")
    search.add_argument("-n", type=int, default=tg_bridge.DEFAULT_LIMIT)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    paths = StatePaths(Settings().STATE_DIR)
    params = {key: value for key, value in vars(args).items() if key != "op"}
    if "n" in params:
        params["limit"] = tg_bridge.clamp(params.pop("n"))
    result = tg_bridge.request(paths, args.op, **params)
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    return 1 if "error" in result else 0


if __name__ == "__main__":
    sys.exit(main())
