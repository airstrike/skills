#!/usr/bin/env python3
"""Render a local JSON mapping of milestones to completion percentages."""

import argparse
import fcntl
import json
import os
import sys
import tempfile
import time
from pathlib import Path


def percentage(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("percentages must be integers from 0 to 100")
    return value


def label(value):
    if not value or not value.isascii() or not value.isprintable() or "=" in value:
        raise ValueError("labels must be printable ASCII without an equals sign")
    return value


def load(path):
    rows = json.loads(path.read_text())
    if not isinstance(rows, dict) or not rows:
        raise ValueError("the state must be a nonempty JSON object")
    return {label(name): percentage(value) for name, value in rows.items()}


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as draft:
        draft.write(content)
    os.replace(draft.name, path)


def update(path, assignments):
    changes = {}
    for assignment in assignments:
        name, separator, value = assignment.partition("=")
        if not separator:
            raise ValueError("each update must be LABEL=PERCENT")
        changes[label(name.strip())] = percentage(int(value))

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = load(path) if path.exists() else {}
        rows.update(changes)
        write(path, json.dumps(rows, indent=2) + "\n")


def render(rows):
    width = max(len(name) for name in rows)
    lines = []
    for name, value in rows.items():
        filled = 10 if value == 100 else min(9, (value + 5) // 10)
        bar = "#" * filled + "." * (10 - filled)
        lines.append(f"{name:<{width}}  [{bar}] {value:3}%")
    return "\n".join(lines) + "\n"


def watch(path, output):
    previous = None
    last_error = None
    while True:
        try:
            snapshot = render(load(path))
        except (OSError, ValueError) as error:
            if str(error) != last_error:
                print(error, file=sys.stderr, flush=True)
                last_error = str(error)
        else:
            last_error = None
            if snapshot != previous:
                if output:
                    write(output, snapshot)
                else:
                    if sys.stdout.isatty():
                        print("\033[2J\033[H", end="")
                    print(snapshot, end="", flush=True)
                previous = snapshot
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path("target/plan/progress.json"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show", help="print the current progress")
    setter = commands.add_parser("set", help="update one or more rows")
    setter.add_argument("rows", nargs="+", metavar="LABEL=PERCENT")
    watcher = commands.add_parser("watch", help="redraw when the state changes")
    watcher.add_argument("--output", type=Path, help="write the current snapshot to a file")
    args = parser.parse_args()

    try:
        if args.command == "set":
            update(args.state, args.rows)
        elif args.command == "show":
            print(render(load(args.state)), end="")
        else:
            if args.output and args.output.resolve() == args.state.resolve():
                raise ValueError("the output must differ from the state file")
            watch(args.state, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
