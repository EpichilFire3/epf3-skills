#!/usr/bin/env python3
"""The status board's records: one private file per session holding what that session asked you.

  records.py                  hook mode: the hook's JSON on stdin updates that session's record
  records.py list             the board as JSON, read by the panel and by whats-left
  records.py dismiss <id>     close a session's open items for good

Wired by install.py on SessionStart, UserPromptSubmit, PermissionRequest, PostToolBatch and Stop.
Standalone on purpose: stdlib only, no imports from the repo, nothing leaves the machine.
"""
from __future__ import annotations

import contextlib
import dataclasses
import datetime
import fcntl
import json
import os
import re
import sys
import time

HOME = os.path.expanduser("~")
STATE_DIR = os.path.join(HOME, ".local", "state", "claude-status-board")
RECORDS_DIR = os.path.join(STATE_DIR, "sessions")
LIVE_DIR = os.path.join(HOME, ".claude", "sessions")  # Claude Code's own file per live process
MAIN = "main"
# A session's first record can be written before its transcript is.
GRACE_SECONDS = 24 * 60 * 60
# UserPromptSubmit also fires for turns nobody typed, and its input names no source.
WAKE_PREFIXES = ("<task-notification>", "<agent-message", "<cross-session-message", "[SYSTEM NOTIFICATION")
# A refused permission prompt stops the turn, so no hook fires; the transcript is the only trace.
REFUSALS = ("The user doesn't want to proceed with this tool use", "[Request interrupted by user")
TAIL_BYTES = 256 * 1024
HEADING = re.compile(r"^(?:#+\s*)?\**\s*Open for you\s*:?\s*\**\s*:?$", re.IGNORECASE)
LIST_LINE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")


@dataclasses.dataclass
class Item:
    kind: str  # "question" or "permission"
    key: str
    text: str
    options: list[str]
    message: str
    asked: float
    agent: str
    state: str  # "open", "closed" or "dismissed"


@dataclasses.dataclass
class Record:
    session: str
    items: list[Item]
    title: str
    folder: str
    transcript: str
    ipc: str
    background: int  # tasks still running when the last turn ended, less those reported finished since
    crons: list[str]  # scheduled prompts, as the Stop input lists them


@dataclasses.dataclass
class Row:
    session: str
    title: str
    project: str
    folder: str
    ipc: str


@dataclasses.dataclass
class BlockedRow(Row):
    need: str
    asked: float
    items: list[dict[str, object]]  # each open item as the panel and whats-left show it


@dataclasses.dataclass
class Board:
    blocked: list[BlockedRow]
    working: list[Row]
    skipped: int


def parse_block(message: str) -> list[tuple[str, list[str]]]:
    """(text, options) of each item in the message's last "Open for you" block."""
    lines, fenced = [], False
    for line in message.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            lines.append(line.rstrip())
    start = max((i for i, line in enumerate(lines) if HEADING.match(line.strip())), default=None)
    if start is None:
        return []
    items, indent = [], 0
    for line in lines[start + 1:]:
        if not line:
            continue
        match = LIST_LINE.match(line)
        if match and (not items or len(match.group(1)) <= indent):
            indent = len(match.group(1))
            items.append((match.group(2), []))
        elif match:
            items[-1][1].append(match.group(2))
        elif items and line[0].isspace():
            text, options = items[-1]
            items[-1] = (f"{text} {line.strip()}", options)
        else:
            break
    return items


def key_of(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())

@contextlib.contextmanager
def locked():
    """One writer at a time: a subagent's hooks and the board write beside the main thread's."""
    os.makedirs(RECORDS_DIR, mode=0o700, exist_ok=True)
    fd = os.open(os.path.join(STATE_DIR, "lock"), os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def record_path(session: str) -> str:
    return os.path.join(RECORDS_DIR, os.path.basename(session) + ".json")


def load(path: str) -> Record | None:
    """The record, None when there is none; ValueError or OSError when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        return None
    try:
        return Record(**{**raw, "items": [Item(**item) for item in raw["items"]]})
    except (KeyError, TypeError) as error:  # a field missing or unknown, or not an object at all
        raise ValueError(f"not a session record: {path}") from error


def save(record: Record) -> None:
    path = record_path(record.session)
    tmp = f"{path}.{os.getpid()}.tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(dataclasses.asdict(record), f)
    os.replace(tmp, path)


def open_items(record: Record) -> list[Item]:
    return [item for item in record.items if item.state == "open"]


def close(items: list[Item], state: str = "closed") -> None:
    for item in items:
        item.state = state


def add_item(record: Record, kind: str, text: str, options: list[str], message: str, agent: str = MAIN) -> None:
    key = key_of(text)
    for item in record.items:
        # Two agents asking the same thing are two prompts: granting one leaves the other waiting.
        if (item.kind, item.key, item.agent) == (kind, key, agent):
            if kind == "permission":  # each prompt is a new ask
                item.state, item.message, item.asked = "open", message, time.time()
                return
            # A repeat keeps the message that first asked; a dismissed item stays closed.
            item.options = options or item.options
            if item.state == "closed":
                item.state = "open"
            return
    record.items.append(Item(kind, key, text, options, message, time.time(), agent, "open"))


def title_of(transcript: str) -> str:
    """Latest /rename title, else latest generated one: the label the session's tab carries."""
    titles = {}
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"custom-title"' in line or '"ai-title"' in line:
                    try:
                        entry = json.loads(line)
                    except ValueError:  # a line still being written
                        continue
                    for field in ("customTitle", "aiTitle"):
                        if isinstance(entry, dict) and entry.get(field):
                            titles[field] = entry[field]
    except OSError:
        pass
    return titles.get("customTitle") or titles.get("aiTitle") or ""


def is_wake(record: Record, prompt: str) -> bool:
    prompt = prompt.strip()
    if prompt.startswith(WAKE_PREFIXES):
        return True
    for cron in record.crons:
        # The Stop input clips a long scheduled prompt and says so; only then is its start enough.
        head, clipped, _ = cron.partition("… [+")
        if prompt.startswith(head.strip()) if clipped else prompt == head.strip():
            return True
    return False


def apply(record: Record, payload: dict[str, object]) -> None:
    event = payload.get("hook_event_name")
    agent = payload.get("agent_id") or MAIN
    if event == "UserPromptSubmit":
        prompt = payload.get("prompt") or ""
        if not is_wake(record, prompt):
            close(open_items(record))
        elif prompt.lstrip().startswith("<task-notification>"):
            # Counted here too: an interrupted or failed turn ends with no Stop to recount.
            record.background = max(0, record.background - prompt.count("<status>"))
    elif event == "PermissionRequest":
        tool = payload.get("tool_name") or "a tool"
        detail = json.dumps(payload.get("tool_input") or {}, indent=2, ensure_ascii=False)
        add_item(record, "permission", f"{tool} {detail}", [], f"Permission to use {tool}\n\n{detail}", agent)
    elif event == "PostToolBatch":
        close([i for i in open_items(record) if i.kind == "permission" and i.agent == agent])
    elif event == "Stop":
        # The turn ran to its end, so the main thread's prompts were all answered.
        close([i for i in open_items(record) if i.kind == "permission" and i.agent == MAIN])
        message = payload.get("last_assistant_message") or ""
        for text, options in parse_block(message):
            add_item(record, "question", text, options, message)
        record.background = sum(t.get("status") in (None, "running", "pending")
                                for t in payload.get("background_tasks") or [])
        record.crons = [c["prompt"].strip() for c in payload.get("session_crons") or []
                        if c.get("prompt", "").strip()]
    elif event == "SessionStart" and payload.get("source") in ("startup", "resume"):
        record.background = 0  # it died with the old process


def hook() -> None:
    payload = json.load(sys.stdin)
    session, event = payload.get("session_id"), payload.get("hook_event_name")
    if not session:
        return
    with locked():
        try:
            record = load(record_path(session))
        except ValueError:
            record = None  # rewritten below; the unreadable one would hide the row for good
        if record is None:
            if event in ("SessionStart", "PostToolBatch"):
                return
            record = Record(session, items=[], title="", folder="", transcript="", ipc="", background=0, crons=[])
        before = dataclasses.asdict(record)
        apply(record, payload)
        if event == "PostToolBatch" and dataclasses.asdict(record) == before:
            return
        record.folder = record.folder or payload.get("cwd") or ""
        record.transcript = payload.get("transcript_path") or record.transcript
        record.ipc = os.environ.get("VSCODE_IPC_HOOK_CLI") or record.ipc
        if event != "PostToolBatch":
            record.title = title_of(record.transcript) or payload.get("session_title") or record.title
        save(record)


def is_alive(pid, start) -> bool:
    try:
        with open(f"/proc/{int(pid)}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[19] == str(start)
    except (OSError, IndexError, TypeError, ValueError):
        return False


def live_sessions() -> dict:
    """session ID -> Claude Code's own entry, for the processes that are still running."""
    found = {}
    try:
        names = os.listdir(LIVE_DIR)
    except OSError:
        return found
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(LIVE_DIR, name), encoding="utf-8") as f:
                entry = json.load(f)
            if is_alive(entry["pid"], entry["procStart"]):
                found[entry["sessionId"]] = entry
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return found


def was_refused(transcript: str, since: float) -> bool:
    try:
        with open(transcript, "rb") as f:
            f.seek(max(0, os.path.getsize(transcript) - TAIL_BYTES))
            lines = f.read().decode(errors="replace").splitlines()
    except OSError:
        return False
    for line in lines:
        if not any(marker in line for marker in REFUSALS):
            continue
        try:
            entry = json.loads(line)
            stamp = datetime.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
            content = entry["message"]["content"]
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        if entry.get("type") != "user" or stamp < since or not isinstance(content, list):
            continue
        for block in content:
            text = block.get("text") or block.get("content") if isinstance(block, dict) else None
            if isinstance(text, str) and text.startswith(REFUSALS):
                return True
    return False


def close_refused(record: Record) -> None:
    refused = []
    for item in open_items(record):
        if item.kind != "permission":
            continue
        transcript = record.transcript
        if item.agent != MAIN:
            transcript = os.path.join(os.path.splitext(transcript)[0], "subagents", f"agent-{item.agent}.jsonl")
        if was_refused(transcript, item.asked):
            refused.append(item)
    if refused:
        close(refused)
        save(record)


def need_of(items: list[Item]) -> str:
    questions = sum(i.kind == "question" for i in items)
    parts = [f"{questions} question{'s' if questions > 1 else ''}"] if questions else []
    if len(items) > questions:
        parts.append("permission")
    return ", ".join(parts)


def board() -> Board:
    blocked, working, skipped = [], [], 0
    live = live_sessions()
    with locked():
        for name in sorted(os.listdir(RECORDS_DIR)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(RECORDS_DIR, name)
            try:
                record = load(path)
                if not os.path.exists(record.transcript):
                    if time.time() - os.path.getmtime(path) > GRACE_SECONDS:
                        os.remove(path)  # it goes with its transcript
                    continue
                close_refused(record)
                entry = live.get(record.session)
                items = open_items(record)
                row = Row(record.session, record.title or (entry or {}).get("name") or "",
                          os.path.basename(record.folder.rstrip("/")) or record.folder, record.folder, record.ipc)
                if items:
                    shown = [{"kind": i.kind, "text": i.text, "options": i.options, "message": i.message}
                             for i in items]
                    blocked.append(BlockedRow(**dataclasses.asdict(row), need=need_of(items),
                                              asked=max(i.asked for i in items), items=shown))
                elif entry and (entry.get("status") in ("busy", "shell") or record.background):
                    working.append(row)
            except (OSError, TypeError, ValueError):
                skipped += 1
    blocked.sort(key=lambda row: row.asked, reverse=True)
    return Board(blocked, working, skipped)


def dismiss(session: str) -> None:
    with locked():
        record = load(record_path(session))
        if record:
            close(open_items(record), "dismissed")
            save(record)


def main(argv: list) -> None:
    if not argv:
        try:
            hook()
        except Exception as error:  # a failing hook costs its row, never the session
            print(f"status-board: {error}", file=sys.stderr)
    elif argv == ["list"]:
        json.dump(dataclasses.asdict(board()), sys.stdout)
    elif len(argv) == 2 and argv[0] == "dismiss":
        dismiss(argv[1])
    else:
        sys.exit("usage: records.py [list | dismiss <session>]")


if __name__ == "__main__":
    main(sys.argv[1:])
