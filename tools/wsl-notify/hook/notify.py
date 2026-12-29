#!/usr/bin/env python3
"""claude-wsl-notify hook: Windows toast (from WSL) when a Claude Code session needs you.

Events (wired by install.py):
  Notification                  permission prompts only (not the idle "waiting for your input")
  PreToolUse on AskUserQuestion Claude asks a multiple-choice question
  Stop (opt-in)                 Claude finished its turn (not while background tasks still run)
  UserPromptSubmit, PostToolUse on AskUserQuestion
                                you answered: remove this session's toast from Action Center
  PermissionRequest             records which agent (main thread or a subagent) the prompt is for
  PostToolBatch                 that agent's tool batch resolved, so its permission prompt was
                                answered: remove the toast too (only if a prompt was recorded)

Toasts are shown under our own AppUserModelId ("Claude Code") so clicking never launches
Claude Desktop. For sessions in a VS Code-family editor, clicking opens
  <scheme>://epichilfire3.claude-session-focus/focus?session=..&ipc=..&folder=..
and the helper extension raises that window and opens the session: where it is already open, else where
claudeCode.preferredLocation says.

Standalone on purpose: stdlib only, no imports from the repo.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

HOME = os.path.expanduser("~")
CONFIG_PATH = os.path.join(HOME, ".local", "share", "claude-wsl-notify", "config.json")
STATE_DIR = os.path.join(HOME, ".local", "state", "claude-wsl-notify")
ASKING_DIR = os.path.join(STATE_DIR, "asking")  # per session: agent_id whose permission prompt is pending
MAIN_THREAD = "main"
AUMID = "ClaudeCode.Notify"
EXT_ID = "epichilfire3.claude-session-focus"
DEFAULTS = {"events": {"input": True, "stop": False}, "sound": True, "debounce_seconds": 5, "clear_on_answer": True}

# Tool results that start background work, the output file each one names, and the id a finished
# task reports back with. An output file quiet for LIVE_SECONDS counts as orphaned.
LAUNCH_PREFIXES = ("Async agent launched", "Command running in background", "Command did not complete within")
OUTPUT_FILE = re.compile(r"(?:output_file: |Output is being written to: )(\S+?\.output)")
COMPLETION = re.compile(r"<tool-use-id>(\w+)</tool-use-id>")
LIVE_SECONDS = 15 * 60

PS_TOAST = r"""
$b = [Security.SecurityElement]::Escape([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__BODY__')))
$l = [Security.SecurityElement]::Escape([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__LAUNCH__')))
$attrs = if ($l) { "activationType='protocol' launch='$l'" } else { "" }
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml("<toast $attrs><visual><binding template='ToastGeneric'><text>$b</text></binding></visual>__AUDIO__</toast>")
$t = [Windows.UI.Notifications.ToastNotification]::new($x)
$t.Tag = '__TAG__'; $t.Group = 'claude'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('__AUMID__').Show($t)
"""

# Remove a session's toast from Action Center once the user has answered it.
PS_CLEAR = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.UI.Notifications.ToastNotificationManager]::History.Remove('__TAG__', 'claude', '__AUMID__')
"""


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user = json.load(f)
        cfg["events"].update(user.get("events", {}))
        cfg.update({k: v for k, v in user.items() if k != "events"})
    except (OSError, ValueError):
        pass
    return cfg


def kind_of(payload: dict, cfg: dict) -> str:
    """'input', 'stop', 'clear' (remove this session's toast), 'ask' (record a pending prompt), or '' when there is nothing to do."""
    event = payload.get("hook_event_name")
    if event in ("UserPromptSubmit", "PostToolUse", "PostToolBatch"):
        # main() decides whether a batch answers the pending prompt, from the record PermissionRequest left.
        return "clear" if cfg.get("clear_on_answer", True) else ""
    if event == "PermissionRequest":
        return "ask" if cfg.get("clear_on_answer", True) else ""
    if event == "Stop":
        # Claude also stops its turn to wait for background subagents or commands; that is a pause.
        return "stop" if cfg["events"].get("stop") and not has_pending_background_task(payload) else ""
    if not cfg["events"].get("input"):
        return ""
    if event == "PreToolUse":
        return "input" if payload.get("tool_name") == "AskUserQuestion" else ""
    if event == "Notification":
        # Only a permission prompt asks for you; the idle reminder and the rest do not toast.
        return "input" if payload.get("notification_type") == "permission_prompt" else ""
    return ""


def has_pending_background_task(payload: dict) -> bool:
    """True if a background task this session launched has not reported back and still looks alive.

    Each launch's output file is touched while the task runs (a subagent's is a link to its own
    transcript), so a launch whose file went quiet is treated as orphaned by a restarted process
    and stops holding toasts back.
    """
    launched, done = {}, set()
    try:
        with open(payload.get("transcript_path") or "", encoding="utf-8", errors="replace") as f:
            for line in f:
                if "<task-notification>" in line:
                    done.update(COMPLETION.findall(line))
                if '"tool_result"' not in line or "will be notified" not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:  # a line still being written
                    continue
                message = entry.get("message") if isinstance(entry, dict) else None
                blocks = message.get("content") if isinstance(message, dict) else None
                for block in blocks if isinstance(blocks, list) else []:
                    if not isinstance(block, dict) or block.get("type") != "tool_result":
                        continue
                    text = block.get("content")
                    if isinstance(text, list):
                        text = " ".join(b["text"] for b in text
                                        if isinstance(b, dict) and isinstance(b.get("text"), str))
                    if not isinstance(text, str) or not text.startswith(LAUNCH_PREFIXES):
                        continue
                    match = OUTPUT_FILE.search(text)
                    if match:
                        launched[block.get("tool_use_id")] = match.group(1)
    except OSError:
        return False
    now = time.time()
    for tool_use_id, output in launched.items():
        if tool_use_id in done:
            continue
        try:
            if now - os.path.getmtime(output) < LIVE_SECONDS:
                return True
        except OSError:
            pass
    return False


def debounced(session_id: str, seconds: float) -> bool:
    """True if this session already toasted within the debounce window (one question can fire two hooks)."""
    stamps = os.path.join(STATE_DIR, "stamps")
    os.makedirs(stamps, exist_ok=True)
    stamp = os.path.join(stamps, session_id or "unknown")
    try:
        if time.time() - os.path.getmtime(stamp) < seconds:
            return True
    except OSError:
        pass
    open(stamp, "w").close()
    return False


def session_name(payload: dict) -> str:
    """Latest /rename title, else latest auto title, else the project folder name."""
    custom = ai = None
    try:
        with open(payload.get("transcript_path") or "", encoding="utf-8") as f:
            for line in f:
                if '"custom-title"' in line or '"ai-title"' in line:
                    entry = json.loads(line)
                    custom = entry.get("customTitle") or custom
                    ai = entry.get("aiTitle") or ai
    except (OSError, ValueError):
        pass
    return custom or ai or os.path.basename(payload.get("cwd") or os.getcwd())


def launch_uri(payload: dict) -> str:
    """Click target for editor-extension sessions; '' (click just dismisses) otherwise."""
    ipc = os.environ.get("VSCODE_IPC_HOOK_CLI", "")
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT") != "claude-vscode" or not ipc or not payload.get("session_id"):
        return ""
    # The helper extension records each window's URI scheme (vscode, cursor, ...) keyed by its IPC socket.
    scheme = "vscode"
    try:
        with open(os.path.join(STATE_DIR, "windows", os.path.basename(ipc) + ".json"), encoding="utf-8") as f:
            scheme = json.load(f).get("scheme") or scheme
    except (OSError, ValueError):
        pass
    query = urllib.parse.urlencode({"session": payload["session_id"], "ipc": ipc, "folder": payload.get("cwd") or ""})
    return f"{scheme}://{EXT_ID}/focus?{query}"


def powershell(script: str) -> None:
    ps = base64.b64encode(script.encode("utf-16-le")).decode()
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)


def main() -> None:
    payload = json.load(sys.stdin)
    cfg = load_config()
    kind = kind_of(payload, cfg)
    # One toast per session: the tag makes a newer toast replace the older one and lets "clear" find it.
    tag = (payload.get("session_id") or "unknown")[:64]
    record = os.path.join(ASKING_DIR, tag)
    agent = payload.get("agent_id") or MAIN_THREAD
    if kind == "ask":
        os.makedirs(ASKING_DIR, exist_ok=True)
        with open(record, "w", encoding="utf-8") as f:
            f.write(agent)
        return
    if kind == "clear":
        try:
            with open(record, encoding="utf-8") as f:
                asking = f.read()
        except OSError:
            asking = None
        # PostToolBatch fires after every batch: it clears only the toast of the agent that asked,
        # and a batch from any other agent leaves the record for the asker's own batch.
        if payload.get("hook_event_name") == "PostToolBatch" and asking != agent:
            return
        if asking is not None:
            os.remove(record)
        powershell(PS_CLEAR.replace("__TAG__", tag).replace("__AUMID__", AUMID))
        return
    if not kind or debounced(payload.get("session_id", ""), float(cfg.get("debounce_seconds", 5))):
        return

    name = session_name(payload)
    if kind == "stop":
        body = f'Claude finished in session "{name}"'
    else:
        need = "choice" if payload.get("hook_event_name") == "PreToolUse" else "permission"
        body = f'Your {need} is needed in Claude session "{name}"'
    audio = ("<audio src='ms-winsoundevent:Notification.Default'/>" if cfg.get("sound", True)
             else "<audio silent='true'/>")
    enc = lambda s: base64.b64encode(s.encode()).decode()
    # base64 is quote-safe, so substituting it into the script cannot inject code
    powershell(PS_TOAST.replace("__BODY__", enc(body[:300])).replace("__LAUNCH__", enc(launch_uri(payload)))
               .replace("__AUDIO__", audio).replace("__TAG__", tag).replace("__AUMID__", AUMID))


if __name__ == "__main__":
    main()
