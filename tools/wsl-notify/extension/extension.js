// Claude Session Focus (part of claude-wsl-notify).
//
// A toast click opens <scheme>://epichilfire3.claude-session-focus/focus?session=<id>&ipc=<socket>&folder=<cwd>.
// The editor hands that URI to whichever window it likes, so the receiving window only broadcasts it
// through a shared file. The window that owns the session (same VSCODE_IPC_HOOK_CLI socket, else same
// folder) raises itself and opens the session in the Claude Code sidebar.
//
// On activation each window also records {scheme, appName} under windows/<socket>.json so the hook
// knows which URI scheme (vscode, vscode-insiders, cursor, ...) to put on the toast.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');

const STATE = path.join(os.homedir(), '.local', 'state', 'claude-wsl-notify');
const REQ = path.join(STATE, 'focus-request.json');
const LOG = path.join(STATE, 'focus.log');
const WINDOWS = path.join(STATE, 'windows');
const MAX_AGE_MS = 15000;
const MY_IPC = process.env.VSCODE_IPC_HOOK_CLI || '';
const MY_WINDOW_FILE = MY_IPC ? path.join(WINDOWS, path.basename(MY_IPC) + '.json') : '';

let lastHandled = '';

function log(msg) {
  try { fs.appendFileSync(LOG, `${new Date().toISOString()} [${vscode.workspace.name}] ${msg}\n`); } catch {}
}

function writeAtomic(file, data) {
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, data);
  fs.renameSync(tmp, file);
}

function ownsRequest(req) {
  if (req.ipc) return req.ipc === MY_IPC;
  const folders = (vscode.workspace.workspaceFolders || []).map((f) => f.uri.path);
  return folders.some((f) => req.folder === f || (req.folder || '').startsWith(f + '/'));
}

function psQuote(s) { return `'${String(s).replace(/'/g, "''")}'`; }

function raiseWindow() {
  // Title is "<file> - <workspace name> - <appName>"; the workspace name already carries the
  // "[WSL: <distro>]" suffix. AttachThreadInput gets past Windows' foreground lock.
  const ps = `
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @"
using System; using System.Text; using System.Runtime.InteropServices;
public class CsfWin {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
  public static string Raise(string needle, string app) {
    IntPtr hit = IntPtr.Zero; string title = "";
    EnumWindows((h, l) => {
      if (!IsWindowVisible(h)) return true;
      var s = new StringBuilder(512); GetWindowText(h, s, 512); var t = s.ToString();
      if (t.EndsWith(app) && t.Contains(needle)) { hit = h; title = t; return false; }
      return true; }, IntPtr.Zero);
    if (hit == IntPtr.Zero) return "no window titled *" + needle + "*" + app;
    IntPtr fg = GetForegroundWindow(); uint p; uint ft = GetWindowThreadProcessId(fg, out p); uint me = GetCurrentThreadId();
    AttachThreadInput(me, ft, true);
    if (IsIconic(hit)) ShowWindow(hit, 9);
    BringWindowToTop(hit); bool ok = SetForegroundWindow(hit);
    AttachThreadInput(me, ft, false);
    return (ok ? "raised: " : "raise failed: ") + title;
  }
}
"@
[CsfWin]::Raise(${psQuote(vscode.workspace.name || '')}, ${psQuote(vscode.env.appName)})
`;
  const enc = Buffer.from(ps, 'utf16le').toString('base64');
  const child = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-EncodedCommand', enc]);
  let out = '';
  child.stdout.on('data', (d) => { out += d; });
  child.stderr.on('data', (d) => { out += d; });
  child.on('close', () => log(out.replace(/\r/g, '').trim().split('\n')
    .filter((l) => !l.includes('CLIXML') && !l.startsWith('<Objs')).join(' | ')));
  child.on('error', (e) => log(`powershell spawn failed: ${e.message}`));
}

async function openSession(session) {
  // Claude Code only routes a programmatic open to the sidebar when its preferred location is
  // "sidebar"; flip it for the call and restore the user's value afterwards.
  const cfg = vscode.workspace.getConfiguration('claudeCode');
  const prev = cfg.inspect('preferredLocation')?.globalValue;
  try {
    if (prev !== 'sidebar') await cfg.update('preferredLocation', 'sidebar', vscode.ConfigurationTarget.Global);
    await vscode.commands.executeCommand('claude-vscode.editor.open', session, undefined, undefined, undefined, undefined,
      { programmatic: 'honor-preferred-location' });
    log(`opened session ${session}`);
  } catch (e) {
    log(`open failed: ${e && e.message}`);
  } finally {
    if (prev !== 'sidebar') await cfg.update('preferredLocation', prev, vscode.ConfigurationTarget.Global);
  }
}

async function check() {
  let req;
  try { req = JSON.parse(fs.readFileSync(REQ, 'utf8')); } catch { return; }
  const id = `${req.session}@${req.ts}`;
  if (id === lastHandled || Date.now() - req.ts > MAX_AGE_MS || !ownsRequest(req)) return;
  lastHandled = id;
  try { fs.unlinkSync(REQ); } catch {}
  log(`handling session ${req.session}`);
  raiseWindow();
  await openSession(req.session);
}

function activate(context) {
  fs.mkdirSync(WINDOWS, { recursive: true });
  if (MY_WINDOW_FILE) {
    writeAtomic(MY_WINDOW_FILE, JSON.stringify({
      scheme: vscode.env.uriScheme, appName: vscode.env.appName, workspace: vscode.workspace.name || '',
    }));
  }
  log(`activated (${vscode.env.appName}, ipc ${MY_IPC ? path.basename(MY_IPC) : 'none'})`);

  context.subscriptions.push(vscode.window.registerUriHandler({
    handleUri(uri) {
      const q = new URLSearchParams(uri.query);
      const session = q.get('session');
      if (uri.path !== '/focus' || !session || !/^[0-9a-f-]{36}$/i.test(session)) { log(`ignored uri ${uri.toString()}`); return; }
      log(`uri received for ${session}`);
      writeAtomic(REQ, JSON.stringify({ session, ipc: q.get('ipc') || '', folder: q.get('folder') || '', ts: Date.now() }));
      check();
    },
  }));
  try {
    const watcher = fs.watch(STATE, (_ev, file) => { if (file === path.basename(REQ)) check(); });
    context.subscriptions.push({ dispose: () => watcher.close() });
  } catch (e) {
    log(`watch failed: ${e.message}`);
  }
}

function deactivate() {
  if (MY_WINDOW_FILE) { try { fs.unlinkSync(MY_WINDOW_FILE); } catch {} }
}

module.exports = { activate, deactivate };
