// Claude Status Board: the view in the right sidebar.
//
// Every row comes from `records.py list`, the reader whats-left uses too, so both list the same
// items. Opening or answering a row goes through a shared request file, because only the window
// that holds a session can see its tabs; every window watches the file and the owner acts. Each
// window also lists its folders under windows/, so the board knows which one to bring forward.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile } = require('child_process');

const HOME = os.homedir();
const STATE = path.join(HOME, '.local', 'state', 'claude-status-board');
const REQUEST = path.join(STATE, 'request.json');
const WINDOWS = path.join(STATE, 'windows');
const MY_WINDOW = path.join(WINDOWS, `${process.pid}.json`);
const CONFIG = path.join(HOME, '.local', 'share', 'claude-status-board', 'config.json');
const NOTIFY_CONFIG = path.join(HOME, '.local', 'share', 'claude-wsl-notify', 'config.json');
const NOTIFY_URI = 'epichilfire3.claude-session-focus/focus';
const MAX_AGE_MS = 30000;
const MY_IPC = process.env.VSCODE_IPC_HOOK_CLI || '';

let lastHandled = '';

function records(args) {
  return new Promise((resolve, reject) => {
    const reader = JSON.parse(fs.readFileSync(CONFIG, 'utf8')).reader;
    execFile('python3', [reader, ...args], { timeout: 10000, maxBuffer: 32 * 1024 * 1024 },
      (error, stdout) => (error ? reject(error) : resolve(stdout)));
  });
}

const within = (folder, roots) => roots.some((root) => folder === root || folder.startsWith(root + path.sep));

const getFolders = () => (vscode.workspace.workspaceFolders || []).map((f) => f.uri.fsPath);

// The socket names the one window; once it is gone (a reload), the folder does.
const owns = (request) => (request.ipc && fs.existsSync(request.ipc)
  ? request.ipc === MY_IPC : within(request.folder, getFolders()));

// The live window holding the row's session: the one on its socket, whose folders need not contain the
// session's folder (a terminal that changed directory), else one whose folders do.
function findWindow(row) {
  let names = [];
  try { names = fs.readdirSync(WINDOWS); } catch {}
  let byFolder;
  for (const name of names) {
    let entry;
    try {
      process.kill(Number(path.basename(name, '.json')), 0);
      entry = JSON.parse(fs.readFileSync(path.join(WINDOWS, name), 'utf8'));
    } catch { continue; } // a window that has gone, or an entry half written
    if (row.ipc && entry.ipc === row.ipc) return entry;
    if (within(row.folder, entry.folders)) byFolder ||= entry;
  }
  return byFolder;
}

const countTabs = () => vscode.window.tabGroups.all.flatMap((g) => g.tabs)
  .filter((t) => t.input instanceof vscode.TabInputWebview && t.input.viewType.includes('claudeVSCodePanel')).length;

// Claude Code types a prompt only into a panel it creates, so a new tab is the one sign the reply is
// there. Titles cannot tell: they repeat, change, and outlive their sessions. The tab list follows
// the command by a moment.
async function hasNewTab(before) {
  for (let tries = 0; tries < 10; tries++) {
    if (countTabs() > before) return true;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return false;
}

async function handle() {
  let request;
  try { request = JSON.parse(fs.readFileSync(REQUEST, 'utf8')); } catch { return; }
  const id = `${request.session}@${request.ts}`;
  if (id === lastHandled || Date.now() - request.ts > MAX_AGE_MS || !owns(request)) return;
  lastHandled = id;
  try { fs.unlinkSync(REQUEST); } catch {}
  const before = countTabs();
  // The command types the prompt into a session it opens and never sends it. Without `programmatic`
  // it would also overwrite the user's claudeCode.preferredLocation setting.
  await vscode.commands.executeCommand('claude-vscode.editor.open', request.session, request.reply || undefined,
    undefined, undefined, undefined, { programmatic: 'pin-to-panel' });
  if (request.reply && !(await hasNewTab(before))) {
    await vscode.env.clipboard.writeText(request.reply);
    vscode.window.showInformationMessage('Reply copied. Paste it into the session.');
  }
}

async function openRow(row, reply) {
  fs.mkdirSync(STATE, { recursive: true, mode: 0o700 });
  const request = { session: row.session, folder: row.folder, ipc: row.ipc, reply, ts: Date.now() };
  fs.writeFileSync(REQUEST, JSON.stringify(request), { mode: 0o600 });
  const here = owns(request);
  await handle();
  const other = here ? undefined : findWindow(row);
  // The notification tool matches a socket alone when given one, so a dead socket is left out for it
  // to match on the folder.
  const ipc = row.ipc && fs.existsSync(row.ipc) ? row.ipc : '';
  if (fs.existsSync(NOTIFY_CONFIG) && (here || ipc || other)) {
    // The notification tool raises the owning window. It opens the session too, without the reply,
    // so the owner gets a moment to open it with the reply first.
    const query = new URLSearchParams({ session: row.session, ipc, folder: row.folder });
    setTimeout(() => vscode.env.openExternal(vscode.Uri.parse(`${vscode.env.uriScheme}://${NOTIFY_URI}?${query}`)),
      here ? 0 : 1500);
  } else if (other && !here && !other.open) {
    vscode.window.showInformationMessage('That window has no folder or saved workspace to open. Switch to it yourself.');
  } else if (!here) {
    // Opening what another window has open brings it forward; with no such window, this opens one.
    await vscode.commands.executeCommand('vscode.openFolder',
      other ? vscode.Uri.parse(other.open) : vscode.Uri.file(row.folder), { forceNewWindow: true });
  }
}

const PAGE = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'nonce-NONCE'; script-src 'nonce-NONCE';">
<style nonce="NONCE">
body { padding: 0 4px; color: var(--vscode-sideBar-foreground, var(--vscode-foreground)); font: var(--vscode-font-size) var(--vscode-font-family); }
h2 { font-size: var(--vscode-font-size); margin-block: 8px 4px; }
ul { list-style: none; margin: 0; padding: 0; }
button { font: inherit; cursor: pointer; border: 0; color: var(--vscode-button-secondaryForeground); background: var(--vscode-button-secondaryBackground); padding-block: 2px; padding-inline: 8px; }
button:hover { background: var(--vscode-button-secondaryHoverBackground); }
button:focus-visible { outline: 1px solid var(--vscode-focusBorder); }
button.row { display: flex; gap: 8px; inline-size: 100%; text-align: start; background: none; color: inherit; padding-inline: 4px; }
button.row:hover { background: var(--vscode-list-hoverBackground); }
button.row[aria-expanded="true"] { background: var(--vscode-list-inactiveSelectionBackground); }
.name { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.need, .note { color: var(--vscode-descriptionForeground); white-space: nowrap; }
.detail { padding-block: 4px 8px; padding-inline: 4px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; border-block-end: 1px solid var(--vscode-widget-border, transparent); }
.actions { display: flex; flex-wrap: wrap; gap: 4px; margin-block: 4px; }
button[aria-pressed="true"] { color: var(--vscode-button-foreground); background: var(--vscode-button-background); }
</style></head><body><main aria-live="polite"><p class="note">Loading</p></main>
<script nonce="NONCE">
const vscode = acquireVsCodeApi();
const main = document.querySelector('main');
let board, selected, picks = {};
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const act = (label, click) => { const b = el('button', label); b.onclick = click; return b; };
function detail(row) {
  const box = el('div', undefined, 'detail');
  const messages = new Set();
  for (const item of row.items || []) {
    if (!messages.has(item.message)) box.append(el('pre', item.message));
    messages.add(item.message);
  }
  const asked = (row.items || []).filter((i) => i.options.length);
  // Picks are kept by item text: the list can change under an unsent answer.
  const chosen = picks[row.session] ||= {};
  for (const item of asked) {
    box.append(el('div', item.text));
    const options = el('div', undefined, 'actions');
    for (const option of item.options) {
      const b = act(option, () => { chosen[item.text] = option; render(); });
      b.setAttribute('aria-pressed', String(chosen[item.text] === option));
      b.dataset.key = row.session + item.text + option;
      options.append(b);
    }
    box.append(options);
  }
  const actions = el('div', undefined, 'actions');
  const action = (label, message) => {
    const b = act(label, () => { const m = message(); if (m) vscode.postMessage(m); });
    b.dataset.key = row.session + label;
    actions.append(b);
  };
  if (asked.length) {
    action('Answer', () => {
      const reply = asked.filter((i) => chosen[i.text]).map((i) => i.text + ': ' + chosen[i.text]).join('\\n');
      return reply && { type: 'open', row, reply };
    });
  }
  action('Open', () => ({ type: 'open', row, reply: '' }));
  if (row.items) action('Dismiss', () => ({ type: 'dismiss', session: row.session }));
  box.append(actions);
  return box;
}
function list(rows) {
  const ul = el('ul');
  for (const row of rows) {
    const li = el('li');
    const b = el('button', undefined, 'row');
    b.dataset.key = row.session;
    b.title = row.project + (row.title ? ': ' + row.title : '');
    b.setAttribute('aria-expanded', String(selected === row.session));
    b.append(el('span', b.title, 'name'), el('span', row.need || 'working', 'need'));
    b.onclick = () => { selected = selected === row.session ? undefined : row.session; render(); };
    li.append(b);
    if (selected === row.session) li.append(detail(row));
    ul.append(li);
  }
  return ul;
}
function render() {
  const focused = document.activeElement && document.activeElement.dataset.key;
  main.replaceChildren();
  if (board.error) main.append(el('p', board.error, 'note'));
  else {
    if (board.blocked.length) main.append(el('h2', 'Needs you (' + board.blocked.length + ')'), list(board.blocked));
    else main.append(el('p', 'Nothing needs you'));
    if (board.working.length) main.append(el('h2', 'Working (' + board.working.length + ')'), list(board.working));
    if (board.skipped) main.append(el('p', board.skipped + ' unreadable record(s) skipped', 'note'));
  }
  if (focused) [...main.querySelectorAll('button')].find((b) => b.dataset.key === focused)?.focus();
}
window.addEventListener('message', (e) => { board = e.data; render(); });
vscode.postMessage({ type: 'ready' });
</script></body></html>`;

function resolveView(view) {
  let last = '';
  const refresh = async () => {
    let text;
    try { text = await records(['list']); } catch (e) {
      text = JSON.stringify({ error: `Cannot read the records: ${e.message}` });
    }
    // Posting only a change keeps focus and scroll where they are.
    if (text !== last) { last = text; view.webview.postMessage(JSON.parse(text)); }
  };
  view.webview.options = { enableScripts: true };
  view.webview.onDidReceiveMessage(async (message) => {
    if (message.type === 'open') await openRow(message.row, message.reply);
    if (message.type === 'dismiss') await records(['dismiss', message.session]);
    if (message.type === 'ready') last = '';
    await refresh();
  });
  const nonce = require('crypto').randomBytes(16).toString('hex');
  view.webview.html = PAGE.replace(/NONCE/g, nonce);
  // A timer, since a process dying changes no file.
  const timer = setInterval(() => { if (view.visible) refresh(); }, 2000);
  view.onDidDispose(() => clearInterval(timer));
}

function activate(context) {
  fs.mkdirSync(WINDOWS, { recursive: true, mode: 0o700 });
  const folders = getFolders();
  const file = vscode.workspace.workspaceFile;
  // Opening a folder of an unsaved workspace, or nothing, would start a second window: left empty.
  const target = file || vscode.workspace.workspaceFolders?.[0]?.uri;
  const open = !file || file.scheme === 'file' ? String(target || '') : '';
  fs.writeFileSync(MY_WINDOW, JSON.stringify({ ipc: MY_IPC, folders, open }), { mode: 0o600 });
  context.subscriptions.push(vscode.window.registerWebviewViewProvider('claudeStatusBoard.view',
    { resolveWebviewView: resolveView }));
  const watcher = fs.watch(STATE, (_event, file) => { if (file === path.basename(REQUEST)) handle(); });
  context.subscriptions.push({ dispose: () => watcher.close() });
  handle(); // a request written before this window existed
}

function deactivate() {
  try { fs.unlinkSync(MY_WINDOW); } catch {}
}

module.exports = { activate, deactivate };
