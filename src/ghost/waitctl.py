"""CLI for workers: register a background wait instead of polling inside the run.

python -m ghost.waitctl add --project kigo --check "<shell>" --say "<what>"
    [--until <regex>] [--fail <regex>] [--every 60] [--timeout 3600] [--then "<next step>"]
python -m ghost.waitctl list
"""

import argparse
import json
import os
import sys
from dataclasses import asdict

from ghost import tg_bridge, waits
from ghost.paths import StatePaths
from ghost.settings import Settings

ALLOWED_KINDS = {"owner", "approved_plan"}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="ghost.waitctl")
    sub = root.add_subparsers(dest="op", required=True)
    add = sub.add_parser("add")
    add.add_argument("--project", required=True)
    add.add_argument("--check", required=True)
    add.add_argument("--say", required=True)
    add.add_argument("--until", default="")
    add.add_argument("--fail", default="")
    add.add_argument("--every", type=int, default=60)
    add.add_argument("--timeout", type=int, default=3600)
    add.add_argument("--then", default="")
    sub.add_parser("list")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    paths = StatePaths(Settings().STATE_DIR)
    paths.ensure()
    if args.op == "list":
        sys.stdout.write(
            json.dumps([asdict(w) for w in waits.active(paths)], indent=1) + "\n"
        )
        return 0
    if os.environ.get(tg_bridge.KIND_ENV, "owner") not in ALLOWED_KINDS:
        sys.stdout.write(
            json.dumps({"error": "waits are allowed only in the owner's runs"}) + "\n"
        )
        return 1
    try:
        wait = waits.add(
            paths,
            project=args.project,
            check=args.check,
            say=args.say,
            every=args.every,
            timeout=args.timeout,
            until=args.until,
            fail=args.fail,
            then=args.then,
        )
    except (ValueError, OSError) as error:
        sys.stdout.write(json.dumps({"error": str(error)}) + "\n")
        return 1
    sys.stdout.write(json.dumps({"wait": wait.id}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
