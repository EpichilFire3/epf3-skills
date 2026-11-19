#!/usr/bin/env python3
"""Show Claude Code's weekly usage-limit warning only from 95% (configurable), not from 70%.

Claude Code shows a usage warning the server sends once the window's utilization reaches a
client-side cutoff of 70%, one gate in its bundled JavaScript:

    if(e.utilization!==void 0&&e.utilization<Ae)return null;     (Ae = 0.7)

This rewrites that gate, in every native Claude Code binary under ~/.local/share/claude/versions/,
so weekly windows (rateLimitType seven_day*) need the configured threshold and the 5-hour window
keeps 70%:

    if(e.utilization<(e.rateLimitType>"r"?.95:Ae))return;        (padded to the same length)

The binary embeds its JavaScript as text, so a same-length edit in place needs no repack. The
patched file is written beside the original and renamed over it, so running sessions keep theirs.

install.py wires this file, run in place from the tools folder of the main checkout, as a Claude
Code SessionStart hook. Claude Code replaces a modified binary when it switches versions, and an
update brings a new unpatched one, so each session start patches whatever lacks it.

  python3 patch.py            patch every version (what the hook runs); prints only on a change
  python3 patch.py --check    report each version's state, change nothing
  python3 patch.py --remove   restore the stock gate in every version
"""
from __future__ import annotations

import json
import mmap
import os
import re
import shutil
import sys
import tempfile
import time
from dataclasses import asdict, dataclass

HOME = os.path.expanduser("~")
INSTALL_DIR = os.path.join(HOME, ".local", "share", "claude-weekly-warning")
CONFIG_PATH = os.path.join(INSTALL_DIR, "config.json")
SEEN_PATH = os.path.join(INSTALL_DIR, "seen.json")  # path -> Seen
RETRY_AFTER = 3600  # seconds before a version whose patch failed (disk full, permissions) is tried again
WARNED_PATH = os.path.join(INSTALL_DIR, "warned.txt")  # versions already reported as unsupported
VERSIONS_DIR = os.path.join(HOME, ".local", "share", "claude", "versions")
TMP_SUFFIX = ".claude-weekly-warning.tmp"
DEFAULT_THRESHOLD = 95  # percent of the weekly window

# The stock gate and our rewrite of it. Minified names differ per version, so they are captured:
# STOCK_RE: group 1 the parameter, group 2 the 70% cutoff variable.
# PATCHED_RE: group 1 the parameter, group 2 the threshold fraction, group 3 the cutoff variable.
STOCK_RE = re.compile(rb"if\(([A-Za-z_$][\w$]*)\.utilization!==void 0&&\1\.utilization<([A-Za-z_$][\w$]*)\)return null;")
PATCHED_RE = re.compile(rb"if\(([A-Za-z_$][\w$]*)\.utilization<\(\1\.rateLimitType>\"r\"\?(\.\d+):([A-Za-z_$][\w$]*)\)\)return; *")


def valid_threshold(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 99


def configured_threshold() -> int:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            value = json.load(f).get("threshold", DEFAULT_THRESHOLD)
    except (OSError, ValueError, AttributeError):
        return DEFAULT_THRESHOLD
    return value if valid_threshold(value) else DEFAULT_THRESHOLD


def format_fraction(threshold: int) -> bytes:
    """95 -> b'.95', 90 -> b'.9', 5 -> b'.05'."""
    return ("." + ("%02d" % threshold).rstrip("0")).encode()


def build_patched_gate(param: bytes, cutoff: bytes, threshold: int, length: int):
    """Our gate padded with spaces to `length`, or None when it would not fit."""
    gate = (b"if(" + param + b".utilization<(" + param + b".rateLimitType>\"r\"?" + format_fraction(threshold)
            + b":" + cutoff + b"))return;")
    return gate + b" " * (length - len(gate)) if len(gate) <= length else None


def list_binaries():
    """Every installed native Claude Code version, oldest first."""
    try:
        names = os.listdir(VERSIONS_DIR)
    except OSError:
        return []
    found = [os.path.join(VERSIONS_DIR, n) for n in names if re.match(r"^\d+\.\d+\.\d+$", n)]
    return sorted((p for p in found if os.path.isfile(p)),
                  key=lambda p: tuple(int(x) for x in os.path.basename(p).split(".")))


@dataclass
class Gate:
    kind: str  # "stock" or "patched"
    offset: int
    text: bytes  # the matched bytes (a patched match includes any spaces after the gate)
    param: bytes  # the minified parameter name
    cutoff: bytes  # the minified 70% cutoff variable
    fraction: bytes | None  # the patched threshold, e.g. b".95"; None for a stock gate


def find_gate(path: str) -> Gate | None:
    """The one gate in the file, or None when there is not exactly one (or the file is empty)."""
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size == 0:  # mmap refuses an empty file
            return None
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    with m:
        stock = list(STOCK_RE.finditer(m))
        patched = list(PATCHED_RE.finditer(m))
        if len(stock) + len(patched) != 1:
            return None
        if stock:
            x = stock[0]
            return Gate("stock", x.start(), x.group(0), x.group(1), x.group(2), None)
        x = patched[0]
        return Gate("patched", x.start(), x.group(0), x.group(1), x.group(3), x.group(2))


def state(path: str, threshold: int) -> str:
    """'patched', 'stale' (stock, or patched with another threshold) or 'unsupported'."""
    gate = find_gate(path)
    if gate is None:
        return "unsupported"
    if gate.kind == "stock":
        return "stale" if build_patched_gate(gate.param, gate.cutoff, threshold, len(gate.text)) else "unsupported"
    return "patched" if gate.fraction == format_fraction(threshold) else "stale"


def write_at(path: str, offset: int, data: bytes) -> None:
    """Copy the file, overwrite `data` at `offset` in the copy, and rename it over the original."""
    fd, tmp = tempfile.mkstemp(prefix=os.path.basename(path) + ".", suffix=TMP_SUFFIX, dir=os.path.dirname(path))
    os.close(fd)
    try:
        shutil.copyfile(path, tmp)
        with open(tmp, "r+b") as f:
            f.seek(offset)
            f.write(data)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def apply(path: str, threshold: int) -> str:
    """Returns 'patched', 'unchanged' or 'unsupported'."""
    gate = find_gate(path)
    if gate is None:
        return "unsupported"
    if gate.fraction == format_fraction(threshold):
        return "unchanged"
    new = build_patched_gate(gate.param, gate.cutoff, threshold, len(gate.text))
    if new is None:
        return "unsupported"
    write_at(path, gate.offset, new)
    return "patched"


def remove(path: str) -> bool:
    """Restore the stock gate byte for byte. True when the file changed."""
    gate = find_gate(path)
    if gate is None or gate.kind != "patched":
        return False
    original = (b"if(" + gate.param + b".utilization!==void 0&&" + gate.param + b".utilization<"
                + gate.cutoff + b")return null;")
    if len(original) > len(gate.text):
        return False
    # Writing only the gate's own bytes leaves any spaces that followed it as they were.
    write_at(path, gate.offset, original)
    return True


@dataclass
class Seen:
    """What the hook last did with one binary, so an unchanged file is not reopened."""
    size: int
    mtime_ns: int
    state: str  # "patched", "unsupported" or "failed"
    threshold: int
    failed_at: int = 0  # epoch seconds, set when state is "failed"


def parse_seen(raw) -> Seen | None:
    """A Seen from one seen.json value, or None when it is not shaped like one."""
    if not isinstance(raw, dict):
        return None
    try:
        entry = Seen(**raw)
    except TypeError:
        return None
    ints = (entry.size, entry.mtime_ns, entry.threshold, entry.failed_at)
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in ints):
        return None
    return entry if entry.state in ("patched", "unsupported", "failed") else None


def load_seen() -> dict:
    """path -> Seen; unreadable or malformed entries are dropped and redone."""
    try:
        with open(SEEN_PATH, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    parsed = {path: parse_seen(value) for path, value in raw.items()}
    return {path: entry for path, entry in parsed.items() if entry is not None}


def save_seen(seen: dict) -> None:
    try:
        os.makedirs(INSTALL_DIR, exist_ok=True)
        with open(SEEN_PATH, "w", encoding="utf-8") as f:
            json.dump({p: asdict(e) for p, e in seen.items()}, f, indent=2)
    except OSError:
        pass


def new_warnings(labels):
    """The labels not reported before, recorded so each unsupported version is reported once."""
    try:
        with open(WARNED_PATH, encoding="utf-8") as f:
            seen = set(f.read().split())
    except OSError:
        seen = set()
    fresh = [label for label in labels if label not in seen]
    if fresh:
        try:
            os.makedirs(INSTALL_DIR, exist_ok=True)
            with open(WARNED_PATH, "a", encoding="utf-8") as f:
                f.write("".join(label + "\n" for label in fresh))
        except OSError:
            pass
    return fresh


def main() -> None:
    args = sys.argv[1:]
    if "--check" in args:
        threshold = configured_threshold()
        print(f"weekly warning from: {threshold}%")
        found = list_binaries()
        for path in found:
            print(f"  {state(path, threshold):<11} {os.path.basename(path)}")
        if not found:
            print(f"  no native Claude Code found in {VERSIONS_DIR}")
        return
    if "--remove" in args:
        for path in list_binaries():
            if remove(path):
                print(f"restored the stock warning gate in {os.path.basename(path)}")
        try:
            os.remove(SEEN_PATH)
        except OSError:
            pass
        return

    # Hook mode: never fail the session, speak only when something changed.
    try:
        threshold = configured_threshold()
        seen = load_seen()
        patched, unsupported = [], []
        now = int(time.time())
        for path in list_binaries():
            try:
                st = os.stat(path)
                prior = seen.get(path)
                if (prior and (prior.size, prior.mtime_ns, prior.threshold) == (st.st_size, st.st_mtime_ns, threshold)
                        and (prior.state != "failed" or now - prior.failed_at < RETRY_AFTER)):
                    continue
                try:
                    result = apply(path, threshold)
                except OSError:
                    seen[path] = Seen(st.st_size, st.st_mtime_ns, "failed", threshold, now)
                    continue
                if result == "patched":
                    patched.append(os.path.basename(path))
                elif result == "unsupported":
                    unsupported.append(os.path.basename(path))
                st = os.stat(path)
                seen[path] = Seen(st.st_size, st.st_mtime_ns,
                                  "unsupported" if result == "unsupported" else "patched", threshold)
            except OSError:
                continue
        seen = {p: v for p, v in seen.items() if os.path.exists(p)}
        save_seen(seen)
        notes = []
        if patched:
            notes.append(f"claude-weekly-warning: Claude Code {', '.join(patched)} now shows the weekly-limit "
                         f"warning only from {threshold}%. New sessions pick it up.")
        unsupported = new_warnings(unsupported)
        if unsupported:
            notes.append("claude-weekly-warning: the usage-warning gate was not found in Claude Code "
                         + ", ".join(unsupported) + "; that version keeps the stock 70% warning.")
        if notes:
            print(json.dumps({"systemMessage": " ".join(notes)}))
    except Exception:  # a hook must not break session start
        pass


if __name__ == "__main__":
    main()
