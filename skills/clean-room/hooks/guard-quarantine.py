#!/usr/bin/env python3
"""PreToolUse guard for the clean room: the dirty side stays on its side.

A clean-mode quarantine is a directory under ~/.cleanroom/<slug>/ (or
$EPF3_CLEANROOM_HOME) holding the original source, the documenter's notes,
the captured fixtures and the audit log. Its manifest.json names the target repo
and what else counts as the original there: upstream URLs, distinctive names,
installed copies, research documents that read the source.

Dirty, and let through: the clean-room-documenter and clean-room-reviewer agents
(by agent_type, which the harness sets inside a subagent) and every call from a
session registered by `: cleanroom-open <slug>` (by session_id, which a subagent
shares with its parent). Checked on Claude Code 2.1.251: settings-level
PreToolUse hooks fire inside subagents, with the parent's session_id and the
agent's frontmatter name as agent_type.

Everyone else is clean and is denied, for every clean-mode quarantine:
- any path under the quarantine root, from any repo;
- inside the target repo only: the installed copies, the dirty research
  documents, a Bash command naming the root, a copy, a document, an upstream URL
  or a distinctive name, a WebFetch of an upstream URL or of a URL with a name as
  a path segment or host label, and a WebSearch naming a name.
Port-mode quarantines are not guarded: a port keeps the original's licence and
may read it.

The two dirty agents may write only under the quarantine root.

Two marker commands are how the skill talks to this guard, and a Bash call made
of nothing but a marker is a no-op for the shell:
  : cleanroom-open <slug>              registers this session as dirty
  : cleanroom-log <slug> <event> [..]  appends an event to the audit log
The audit log, audit.jsonl, is written only here. Each line carries the sha256
of the line before it, so an edit or a deletion breaks the chain.

Wired by setup-skills for every repo. With no quarantine root it returns at
once. Reads the hook JSON on stdin; prints a deny decision or nothing.
"""
import hashlib
import json
import os
import re
import sys
import time
from collections import namedtuple

ROOT = os.path.realpath(os.environ.get("EPF3_CLEANROOM_HOME")
                        or os.path.join(os.path.expanduser("~"), ".cleanroom"))
DIRTY_AGENTS = {"clean-room-documenter", "clean-room-reviewer"}
WRITE_TOOLS = ("Edit", "Write", "NotebookEdit")
PATH_FIELDS = ("file_path", "notebook_path", "path")
MARKER = re.compile(r"^\s*:\s+cleanroom-(open|log)\s+([a-z0-9][a-z0-9-]*)(?:\s+(\S+))?(?:\s+(.*?))?\s*$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
GAP = ("Clean-side work reads only the released spec and its fixtures. What the spec does not "
       "answer is a spec gap: report it (needs context, or a divergence on the ticket) and a "
       "person runs /clean-room {slug} gap from the dirty session.")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def audit(qdir, entry):
    """Append one hash-chained line. Never raises: a guard that crashes allows the call."""
    path = os.path.join(qdir, "audit.jsonl")
    try:
        os.makedirs(qdir, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as f:
            try:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX)
            except (ImportError, OSError):
                pass
            f.seek(0)
            lines = f.read().splitlines()
            prev = hashlib.sha256(lines[-1].encode("utf-8")).hexdigest() if lines else "0" * 64
            entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **entry, "prev": prev}
            f.write(json.dumps(entry, sort_keys=True) + "\n")
    except OSError:
        pass


def read_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except OSError:
        return set()


def quarantines():
    out = []
    try:
        names = sorted(os.listdir(ROOT))
    except OSError:
        return out
    for name in names:
        qdir = os.path.join(ROOT, name)
        if not (SLUG.match(name) and os.path.isdir(qdir)):
            continue
        try:
            with open(os.path.join(qdir, "manifest.json"), encoding="utf-8") as f:
                manifest = json.load(f)
        except (OSError, ValueError):
            manifest = {"mode": "clean"}  # being set up, or damaged: guard it as clean
        if manifest.get("mode", "clean") != "clean":
            continue
        out.append((name, qdir, manifest, read_lines(os.path.join(qdir, "sessions"))))
    return out


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


def resolve(p, cwd):
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(p)))


def reaches(full, slug):
    """A resolved path is inside this quarantine, or is the root or a glob across it."""
    if not under(full, ROOT):
        return False
    seg = os.path.relpath(full, ROOT).split(os.sep)[0]
    return seg in (".", slug) or bool(re.search(r"[*?\[{]", seg))


def names_quarantine(cmd, slug):
    """A command that names this quarantine, the root itself, or a glob or variable across it."""
    bases = {".cleanroom", ROOT}
    for base in bases:
        for m in re.finditer(re.escape(base) + r"(?:[/\\]([^\s'\"/\\;|&)]*))?", cmd):
            seg = m.group(1) or ""
            if seg in ("", slug) or re.search(r"[*?\[{$]", seg):
                return True
    return False


def word(name, text):
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text, re.I)


def strip_scheme(url):
    return re.sub(r"^[a-z]+://", "", url.strip().lower()).rstrip("/")


def hit(slug, qdir, manifest, tool, ti, cwd, project):
    """Why this call reaches the dirty side of this quarantine, or None."""
    repo = manifest.get("repo")
    in_repo = bool(repo) and under(os.path.realpath(project), os.path.realpath(repo))
    copies = [os.path.realpath(p) for p in manifest.get("local_copies", [])]
    docs = [os.path.realpath(p) for p in manifest.get("research", [])]
    names = [n for n in manifest.get("names", []) if n]
    upstream = [strip_scheme(u) for u in manifest.get("upstream", []) if u.strip()]

    if tool == "Bash":
        cmd = ti.get("command") or ""
        low = cmd.lower()
        if names_quarantine(cmd, slug):
            return "the command names the quarantine"
        if not in_repo:
            return None
        for p in copies + docs:
            rel = os.path.relpath(p, os.path.realpath(repo)) if repo else p
            if p.lower() in low or (not rel.startswith("..") and rel.lower() in low):
                return f"the command names {rel}, a copy of the original"
        for u in upstream:
            if u in low:
                return f"the command names {u}, the original's upstream"
        for n in names:
            if word(n, cmd):
                return (f"the command names '{n}', the original. Use the Grep tool to find "
                        "our own call sites, and Edit to change them")
        return None

    if tool == "WebFetch":
        if not in_repo:
            return None
        url = strip_scheme(ti.get("url") or "")
        for u in upstream:
            if url.startswith(u):
                return f"{u} is the original's upstream"
        host, _, rest = url.partition("/")
        parts = set(host.split(".")) | set(re.split(r"[/?#&=]", rest))
        for n in names:
            if n.lower() in parts:
                return f"the URL names '{n}', the original"
        return None

    if tool == "WebSearch":
        q = ti.get("query") or ""
        for n in names if in_repo else []:
            if word(n, q):
                return f"the query names '{n}', the original"
        return None

    targets = [ti.get(f) for f in PATH_FIELDS if ti.get(f)]
    if tool == "Glob" and os.path.isabs(os.path.expanduser(ti.get("pattern") or "")):
        targets.append(ti["pattern"])
    for t in targets:
        full = resolve(t, cwd)
        if reaches(full, slug):
            return f"{t} is inside the quarantine"
        if in_repo and any(under(full, c) for c in copies):
            return f"{t} is a copy of the original"
        if in_repo and full in docs:
            return f"{t} is research that read the original's source"
    return None


# What the guard does with one call. kind "marker": a marker command, in match. kind "deny":
# message is the denial; qdir and entry are the audit line to write, when there is one.
Verdict = namedtuple("Verdict", "kind message qdir entry match", defaults=("", None, None, None))


def judge(event):
    """The guard's Verdict for this call, or None to let it through. Writes nothing, so the
    one-shot run guard can ask it before approving a call."""
    tool = event.get("tool_name") or ""
    ti = event.get("tool_input") or {}
    sid = event.get("session_id") or ""
    agent = (event.get("agent_type") or "").split(":")[-1]
    cwd = event.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd

    if tool == "Bash":
        m = MARKER.match(ti.get("command") or "")
        if m:
            return Verdict("marker", match=m)

    if agent in DIRTY_AGENTS:
        if tool in WRITE_TOOLS:
            target = next((ti.get(f) for f in PATH_FIELDS if ti.get(f)), None)
            if target and not under(resolve(target, cwd), ROOT):
                return Verdict("deny", f"{agent} writes only inside the quarantine ({ROOT}/<slug>/). "
                               f"{target} is outside it. Everything the clean side receives leaves "
                               "through the release.")
        return None

    for slug, qdir, manifest, sessions in quarantines():
        if sid and sid in sessions:
            continue
        why = hit(slug, qdir, manifest, tool, ti, cwd, project)
        if why:
            return Verdict("deny", f"Clean room '{slug}': {why}. This session is on the clean "
                                   "side. " + GAP.format(slug=slug),
                           qdir, {"event": "deny", "session": sid, "agent": agent or "main",
                                  "tool": tool, "why": why})
    return None


def main():
    if not os.path.isdir(ROOT):
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    verdict = judge(event)
    if verdict is None:
        return
    if verdict.kind == "marker":
        verb, slug, what, rest = verdict.match.groups()
        sid = event.get("session_id") or ""
        qdir = os.path.join(ROOT, slug)
        if verb == "open":
            os.makedirs(qdir, exist_ok=True)
            if sid and sid not in read_lines(os.path.join(qdir, "sessions")):
                with open(os.path.join(qdir, "sessions"), "a", encoding="utf-8") as f:
                    f.write(sid + "\n")
            audit(qdir, {"event": "open", "session": sid,
                         "cwd": os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()})
        elif os.path.isdir(qdir):
            audit(qdir, {"event": what or "note", "detail": rest or "", "session": sid,
                         "agent": (event.get("agent_type") or "").split(":")[-1]})
        return
    if verdict.entry:
        audit(verdict.qdir, verdict.entry)
    deny(verdict.message)


if __name__ == "__main__":
    main()
