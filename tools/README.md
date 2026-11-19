# epf3 tools

Tools and improvements for [Claude Code](https://claude.com/claude-code). They live in the `tools` folder of the
epf3-skills repository, each in its own folder with its own README, installer and uninstaller, so you
can use one tool without the others.

## Tools

| Tool | What it does |
|---|---|
| [wsl-notify](wsl-notify/) | Native Windows toasts for Claude Code running in WSL. Clicking a toast opens that exact session in the VS Code Claude sidebar. |
| [input-cap](input-cap/) | Caps the height of the Claude Code VS Code chat input so long drafts scroll instead of covering the chat. Survives extension updates. |

## Usage

```bash
git clone git@github.com:EpichilFire3/epf3-skills.git
cd epf3-skills/tools/<tool>
```

Then follow that tool's README.

## Adding a tool

- Give it its own folder under the `tools` folder with a `README.md`.
- Keep it self-contained: no imports across tool folders.
- If it changes `~/.claude/settings.json` or anything else outside the repo, ship an `install.py` and
  an `uninstall.py` that undoes it, and support `--dry-run`.
- Add a row to the table above.

## License

MIT, see [LICENSE](LICENSE).
