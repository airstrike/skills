#!/usr/bin/env python3
"""Send messages between local Codex and Claude Code sessions."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time


PEER = {"codex": "claude", "claude": "codex"}
DEFAULT_DB = Path.home() / ".local/state/peer-mail/messages.sqlite3"
ROOM = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS message (
        id INTEGER PRIMARY KEY, room TEXT NOT NULL, sender TEXT NOT NULL,
        recipient TEXT NOT NULL, body TEXT NOT NULL, reply_to INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, read_at TEXT)""")
    db.execute("""CREATE INDEX IF NOT EXISTS inbox
        ON message (room, recipient, read_at, id)""")
    return db


def send(db, role, room, body, reply_to=None):
    if not isinstance(body, str) or not body.strip() or len(body) > 20000:
        raise ValueError("Message must have between 1 and 20,000 characters.")
    with db:
        if reply_to is not None:
            parent = db.execute("SELECT 1 FROM message WHERE room = ? AND id = ?", (room, reply_to)).fetchone()
            if parent is None:
                raise ValueError("Reply target must be a message in this room.")
        row = db.execute(
            "INSERT INTO message (room, sender, recipient, body, reply_to) VALUES (?, ?, ?, ?, ?)",
            (room, role, PEER[role], body, reply_to),
        )
    return {"id": row.lastrowid, "to": PEER[role], "room": room}


def inbox(db, role, room, wait=0, history=False, after=0):
    if not isinstance(wait, int) or not 0 <= wait <= 20:
        raise ValueError("Wait must be between 0 and 20 seconds.")
    if type(after) is not int or after < 0:
        raise ValueError("The message cursor must be a nonnegative ID.")
    deadline = time.monotonic() + wait
    while True:
        rows = db.execute(
            """SELECT id, sender, recipient, body, reply_to, created_at, read_at
               FROM message WHERE room = ? AND id > ? AND
               ((? AND (sender = ? OR recipient = ?)) OR (recipient = ? AND read_at IS NULL))
               ORDER BY id LIMIT 50""",
            (room, after, history, role, role, role),
        ).fetchall()
        remaining = deadline - time.monotonic()
        if rows or remaining <= 0:
            return {"room": room, "messages": [dict(row) for row in rows]}
        time.sleep(min(0.25, remaining))


def ack(db, role, room, id):
    with db:
        row = db.execute(
            """UPDATE message SET read_at = COALESCE(read_at, CURRENT_TIMESTAMP)
               WHERE room = ? AND recipient = ? AND id = ?""",
            (room, role, id),
        )
    if not row.rowcount:
        raise ValueError("Message does not exist in this inbox.")
    return {"read": id}


def run(role, path, name, args):
    room = args.get("room")
    if not isinstance(room, str) or not re.fullmatch(ROOM, room):
        raise ValueError("Use a room name of 1–64 letters, digits, dots, dashes, or underscores.")
    with closing(connect(path)) as db:
        if name == "send":
            return send(db, role, **args)
        if name == "inbox":
            return inbox(db, role, **args)
        if name == "ack":
            return ack(db, role, **args)
        raise ValueError(f"Unknown tool: {name}")


ROOM_ARG = {"type": "string", "pattern": f"^{ROOM}$", "description": "Shared project or task room, such as veere."}
TOOL_ARGS = {
    "send": ("Queue a message to the other agent in this room.",
             {"body": {"type": "string", "maxLength": 20000}, "reply_to": {"type": "integer"}}, ["body"]),
    "inbox": ("Read unread messages. Wait up to 20 seconds, or read both directions with history.",
              {"wait": {"type": "integer", "minimum": 0, "maximum": 20},
               "history": {"type": "boolean"}, "after": {"type": "integer", "minimum": 0}}, []),
    "ack": ("Mark a processed inbound message as read.", {"id": {"type": "integer"}}, ["id"]),
}


def mcp(role, path):
    tools = [
        {"name": name, "description": description,
         "inputSchema": {"type": "object", "properties": {"room": ROOM_ARG, **properties},
                         "required": ["room", *required], "additionalProperties": False}}
        for name, (description, properties, required) in TOOL_ARGS.items()
    ]
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        method = request.get("method")
        params = request.get("params", {})
        response = {"jsonrpc": "2.0", "id": request["id"]}
        if method == "initialize":
            response["result"] = {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                                  "capabilities": {"tools": {}},
                                  "serverInfo": {"name": "peer-mail", "version": "1.0.0"}}
        elif method == "ping":
            response["result"] = {}
        elif method == "tools/list":
            response["result"] = {"tools": tools}
        elif method == "tools/call":
            try:
                result = run(role, path, params["name"], params.get("arguments", {}))
                response["result"] = {"content": [{"type": "text", "text": json.dumps(result)}]}
            except (KeyError, TypeError, ValueError, sqlite3.Error) as error:
                response["result"] = {"isError": True, "content": [{"type": "text", "text": str(error)}]}
        else:
            response["error"] = {"code": -32601, "message": "Method not found"}
        print(json.dumps(response), flush=True)


def ask(role, cwd, prompt, timeout):
    peer = PEER[role]
    executable = shutil.which(peer) or str(Path.home() / ".local/bin" / peer)
    if peer == "claude":
        command = [executable, "-p", "--output-format", "text", "--strict-mcp-config",
                   "--permission-mode", "default", "--tools", "Read,Glob,Grep",
                   "--allowedTools", "Read,Glob,Grep", "--no-session-persistence"]
    else:
        command = [executable, "-a", "never", "exec", "--sandbox", "read-only", "--skip-git-repo-check",
                   "--ephemeral", "--ignore-user-config", "-"]
    request = f"{role} asks for a read-only consultation. Reply directly and make no changes.\n\n{prompt}\n"
    result = subprocess.run(command, cwd=cwd, input=request, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        details = (result.stderr.strip() or result.stdout.strip()).splitlines()
        message = "\n".join(details[-5:])
        raise RuntimeError(f"{peer} exited with status {result.returncode}. {message}")
    if not result.stdout.strip():
        raise RuntimeError(f"{peer} returned no answer.")
    return result.stdout.strip()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=PEER, help="Your identity as the sender or reader")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("mcp")
    send_cmd = commands.add_parser("send")
    send_cmd.add_argument("room")
    send_cmd.add_argument("body", help="Use - to read message text from stdin")
    send_cmd.add_argument("--reply-to", type=int)
    inbox_cmd = commands.add_parser("inbox")
    inbox_cmd.add_argument("room")
    inbox_cmd.add_argument("--wait", type=int, default=0)
    inbox_cmd.add_argument("--history", action="store_true")
    inbox_cmd.add_argument("--after", type=int, default=0)
    ack_cmd = commands.add_parser("ack")
    ack_cmd.add_argument("room")
    ack_cmd.add_argument("id", type=int)
    ask_cmd = commands.add_parser("ask")
    ask_cmd.add_argument("prompt", help="Use - to read the request from stdin")
    ask_cmd.add_argument("--cwd", type=Path, default=Path.cwd())
    ask_cmd.add_argument("--timeout", type=int, default=120)
    args = vars(parser.parse_args())
    role, path, command = (args.pop(key) for key in ("role", "db", "command"))
    try:
        if command == "mcp":
            mcp(role, path)
        elif command == "ask":
            if args["prompt"] == "-":
                args["prompt"] = sys.stdin.read()
            if not args["prompt"].strip() or not 1 <= args["timeout"] <= 600:
                raise ValueError("Provide a question and a timeout between 1 and 600 seconds.")
            print(ask(role, **args))
        else:
            if command == "send" and args["body"] == "-":
                args["body"] = sys.stdin.read()
            print(json.dumps(run(role, path, command, args), ensure_ascii=False, indent=2))
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
