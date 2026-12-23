const vscode = require('vscode');

const ORDINALS = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth'];
const isClaudeTab = (t) =>
  t.input instanceof vscode.TabInputWebview && t.input.viewType.includes('claudeVSCodePanel');

let busy = false;
let timer;

function focusGroup(column) {
  if (column < 1 || column > ORDINALS.length) return Promise.resolve();
  return vscode.commands.executeCommand(`workbench.action.focus${ORDINALS[column - 1]}EditorGroup`);
}

function claudeGroup(groups) {
  let best;
  for (const g of groups) {
    const claude = g.tabs.filter(isClaudeTab).length;
    if (claude > 0 && claude >= g.tabs.length - claude && (!best || claude > best.claude)) best = { g, claude };
  }
  return best && best.g;
}

async function moveRight(force) {
  if (busy) return;
  if (!force && !vscode.workspace.getConfiguration('claudeGroupRight').get('enabled', true)) return;
  if (vscode.workspace.getConfiguration('workbench.editor').get('openSideBySideDirection') === 'down') return;

  const groups = [...vscode.window.tabGroups.all].sort((a, b) => a.viewColumn - b.viewColumn);
  if (groups.length < 2) return;
  const claude = claudeGroup(groups);
  const last = groups[groups.length - 1].viewColumn;
  if (!claude || claude.viewColumn === last) return;

  busy = true;
  try {
    const from = claude.viewColumn;
    const active = vscode.window.tabGroups.activeTabGroup.viewColumn;
    await focusGroup(from);
    for (let i = from; i < last; i++) {
      await vscode.commands.executeCommand('workbench.action.moveActiveEditorGroupRight');
    }
    if (active !== from) await focusGroup(active > from ? active - 1 : active);
  } finally {
    busy = false;
  }
}

function schedule() {
  clearTimeout(timer);
  timer = setTimeout(() => moveRight(false), 300);
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand('claudeGroupRight.moveNow', () => moveRight(true)),
    vscode.window.tabGroups.onDidChangeTabGroups((e) => {
      if (e.opened.length || e.closed.length) schedule();
    }),
    vscode.window.tabGroups.onDidChangeTabs((e) => {
      if (e.opened.some(isClaudeTab)) schedule();
    }),
    { dispose: () => clearTimeout(timer) }
  );
  schedule();
}

module.exports = { activate, deactivate() {} };
