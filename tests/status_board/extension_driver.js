"use strict";
// Runs the status board's extension.js under node, standing in for the `vscode` module the editor
// supplies (ledger, Bundle, Externals). Reads one job as JSON on stdin:
//   { extension, request, folders, tabs: [{label, viewType}], steps: [{message | request, until: [name]}] }
// and prints what the extension asked of the editor:
//   { html, commands: [{command, args}], clipboard, infos, external, posted }
// A step's `until` names the lists that must hold something before the next step. "commands" waits for one
// that brings a session or a folder forward; "cleared" waits for an empty blocked list posted to the page.

const fs = require("fs");
const Module = require("module");

const NOW = 1800000000000;
const LIMIT_MS = 20000;
Date.now = () => NOW;

const job = JSON.parse(fs.readFileSync(0, "utf8"));
const seen = { commands: [], clipboard: [], infos: [], external: [], posted: [] };
const watchers = new Set();

function note(kind, value) {
  seen[kind].push(value);
  for (const check of [...watchers]) check();
}

const FORWARD = ["claude-vscode.editor.open", "vscode.openFolder"];

function happened(name) {
  if (name === "commands") return seen.commands.some((call) => FORWARD.includes(call.command));
  if (name === "cleared") return seen.posted.some((data) => data.blocked && data.blocked.length === 0);
  return seen[name].length > 0;
}

function until(names) {
  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(limit);
      watchers.delete(check);
      setImmediate(resolve);
    };
    const check = () => {
      if (names.every(happened)) finish();
    };
    const limit = setTimeout(finish, LIMIT_MS);
    watchers.add(check);
    check();
  });
}

function uri(scheme, path, text) {
  const made = { scheme, path, fsPath: path };
  Object.defineProperty(made, "toString", { value: () => text, enumerable: false });
  return made;
}

class TabInputWebview {
  constructor(viewType) {
    this.viewType = viewType;
  }
}

const providers = {};
const disposable = () => ({ dispose() {} });

const vscode = {
  TabInputWebview,
  Uri: {
    parse: (text) => uri(text.split(":")[0], text.slice(text.indexOf(":") + 1), text),
    file: (path) => uri("file", path, `file://${path}`),
  },
  window: {
    registerWebviewViewProvider(id, provider) {
      providers[id] = provider;
      return disposable();
    },
    tabGroups: {
      all: [{ tabs: job.tabs.map((tab) => ({ label: tab.label, input: new TabInputWebview(tab.viewType) })) }],
    },
    showInformationMessage(text) {
      note("infos", text);
      return Promise.resolve(undefined);
    },
  },
  env: {
    uriScheme: "vscode",
    clipboard: {
      writeText(text) {
        note("clipboard", text);
        return Promise.resolve();
      },
    },
    openExternal(target) {
      note("external", String(target));
      return Promise.resolve(true);
    },
  },
  commands: {
    executeCommand(command, ...args) {
      note("commands", { command, args });
      return Promise.resolve(undefined);
    },
  },
  workspace: {
    workspaceFolders: job.folders.map((folder) => ({ uri: uri("file", folder, `file://${folder}`) })),
  },
};

const load = Module._load;
Module._load = function (name, ...rest) {
  return name === "vscode" ? vscode : load.call(this, name, ...rest);
};

async function main() {
  const listeners = [];
  const view = {
    visible: true,
    onDidDispose: disposable,
    webview: {
      options: {},
      html: "",
      onDidReceiveMessage(listener) {
        listeners.push(listener);
        return disposable();
      },
      postMessage(data) {
        note("posted", data);
        return Promise.resolve(true);
      },
    },
  };

  await require(job.extension).activate({ subscriptions: [] });
  await providers["claudeStatusBoard.view"].resolveWebviewView(view);
  for (const step of job.steps) {
    if (step.request) {
      fs.writeFileSync(job.request, JSON.stringify({ ...step.request, ts: NOW }));
    } else {
      for (const listener of listeners) await listener(step.message);
    }
    await until(step.until);
  }
  return { html: view.webview.html, ...seen };
}

main().then(
  (result) => process.stdout.write(JSON.stringify(result), () => process.exit(0)),
  (error) => {
    console.error(error);
    process.exit(1);
  },
);
