// Keeps the Claude Code webview patched so the first Enter on a half-typed slash command completes
// its name instead of sending it. Re-applies after Claude Code updates (new version folder).
const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { patchFile, restoreFile } = require('./patch');

const CLAUDE_ID = 'anthropic.claude-code';
let out;

function bundlePath() {
  const ext = vscode.extensions.getExtension(CLAUDE_ID);
  if (!ext) return undefined;
  const file = path.join(ext.extensionPath, 'webview', 'index.js');
  return fs.existsSync(file) ? { file, version: ext.packageJSON.version } : undefined;
}

async function offerReload(message) {
  const pick = await vscode.window.showInformationMessage(message, 'Reload Window');
  if (pick === 'Reload Window') vscode.commands.executeCommand('workbench.action.reloadWindow');
}

function apply(manual) {
  if (!vscode.workspace.getConfiguration('claudeSlashEnter').get('enabled', true) && !manual) return;
  const b = bundlePath();
  if (!b) return;
  let status;
  try {
    status = patchFile(b.file);
  } catch (err) {
    out.appendLine(`${b.version}: patch failed: ${err.message}`);
    vscode.window.showWarningMessage(`Claude slash-Enter: could not patch Claude Code ${b.version}: ${err.message}`);
    return;
  }
  out.appendLine(`${b.version}: ${status}`);
  if (status === 'patched') {
    offerReload(`Claude slash-Enter: patched Claude Code ${b.version}. Reload the window to use it.`);
  } else if (status === 'nomatch') {
    vscode.window.showWarningMessage(
      `Claude slash-Enter: Claude Code ${b.version} changed its slash menu code; the patch no longer fits and was not applied.`
    );
  } else if (manual) {
    vscode.window.showInformationMessage(`Claude slash-Enter: Claude Code ${b.version} is already patched.`);
  }
}

function restore() {
  const b = bundlePath();
  if (!b) return;
  const status = restoreFile(b.file);
  out.appendLine(`${b.version}: ${status}`);
  if (status === 'restored') {
    vscode.workspace.getConfiguration('claudeSlashEnter').update('enabled', false, vscode.ConfigurationTarget.Global);
    offerReload(`Claude slash-Enter: restored stock Claude Code ${b.version} and turned the patch off. Reload to use it.`);
  } else {
    vscode.window.showInformationMessage(`Claude slash-Enter: Claude Code ${b.version} is not patched.`);
  }
}

function activate(context) {
  out = vscode.window.createOutputChannel('Claude Slash Enter');
  context.subscriptions.push(
    out,
    vscode.commands.registerCommand('claudeSlashEnter.apply', () => apply(true)),
    vscode.commands.registerCommand('claudeSlashEnter.restore', restore),
    vscode.extensions.onDidChange(() => apply(false))
  );
  apply(false);
}

module.exports = { activate, deactivate() {} };
