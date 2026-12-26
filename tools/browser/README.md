# claude-browser

Part of the [epf3 tools](../README.md).

Connects [Claude Code](https://claude.com/claude-code) to the browser you already have open on
Windows, signed in as you, once per machine. The browser is always on the Windows side; Claude Code
may run in WSL or in native Windows.

Every Claude Code session on the machine can then act in that browser.

## How it works

It registers [chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp), at a
pinned version, without usage statistics and without sending traced URLs to Google's CrUX API (so
performance traces carry no field data), as the user-scope MCP server `chrome-devtools`, pointed
at your browser's profile folder with `--autoConnect`. From WSL the server is started through
`cmd.exe`, so it runs on Windows Node and `npx` fetches it from the npm registry on first use.

Chrome and Edge use the same path as Brave, but only Brave has been run. Firefox is not supported.

## Requirements

- Node.js on Windows.
- Chrome 144 or later, or a Chromium browser of that base.
- WSL with `powershell.exe` reachable, or native Windows.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/browser
python3 install.py --dry-run          # show the browser and the server entry
python3 install.py                    # or: python3 install.py --browser edge
```

The browser is `--browser`, else the one saved by an earlier install, else your Windows default
browser. Then turn on remote debugging, which only you can do: open
`chrome://inspect/#remote-debugging` (`edge://`, `brave://`), turn it on, and click Allow when the
browser asks. The installer never starts, closes or restarts a browser.

`python3 install.py --decline` records that you do not want it, so `/setup-skills` stops asking. It is
refused while the browser is connected: run `uninstall.py` first.

## Uninstall

```bash
python3 uninstall.py --dry-run
python3 uninstall.py
```

## What it changes

- The user-scope `chrome-devtools` MCP server, through `claude mcp`. An entry of that name that
  already runs `chrome-devtools-mcp` is replaced, and uninstall puts it back. Any other server under
  that name is left alone and the install refuses.
- `~/.local/share/claude-browser/`: `config.json` (the browser, the entry written, the entry
  replaced), which marks the tool installed, or `declined`.

While it is installed, `/setup-skills` does not add the `chrome-devtools-mcp` plugin to a repo, and
removes it at local scope.
