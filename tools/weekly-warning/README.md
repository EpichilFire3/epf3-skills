# claude-weekly-warning

Part of the [epf3 tools](../README.md).

Stops [Claude Code](https://claude.com/claude-code) from showing "You've used N% of your weekly
limit" from 70% onwards. The weekly warning shows only from 95% (or the threshold you choose). The
5-hour and usage-credit warnings are unchanged.

## How it works

Claude Code has no setting for this. It shows a usage warning the server sends once the window is
at least 70% used, a cutoff written into its bundled JavaScript as one gate:

```
if(e.utilization!==void 0&&e.utilization<Ae)return null;      Ae = 0.7
```

`patch.py` rewrites that gate so weekly windows (`seven_day`, `seven_day_opus`, `seven_day_sonnet`,
`seven_day_overage_included`) need the threshold and every other window keeps 70%:

```
if(e.utilization<(e.rateLimitType>"r"?.95:Ae))return;         padded to the same length
```

The native binary carries its JavaScript as text, so the edit is the same length and in place: no
unpacking, no repacking, nothing from npm. The patched file is written beside the original and
renamed over it, so running sessions keep the binary they started with. Minified names change
between versions; the gate is matched by shape, and a version where it is not found exactly once is
left alone and reported once.

Claude Code replaces a modified binary when it switches versions, and an update installs a new,
unpatched one. So `install.py` wires `patch.py`, run in place from the tools folder, as a
`SessionStart` hook: every session start patches any version that lacks it and says so in one line.
A version it already handled is skipped by its size and modification time, so a quiet start costs
nothing, and a patch that failed (a full disk, say) is not tried again for an hour. Sessions started
after a patch get the new threshold; the session whose start did the patching is already running the
old binary, so it keeps the stock warning.

When Claude Code re-checks a version it already has (`claude update`, or the updater of a session
still on an older version), a patched binary fails the checksum in Anthropic's signed manifest and is
downloaded again. The next session start patches it again. This tool deliberately leaves that check
alone rather than teaching it to accept the patched file, which is what tweakcc does.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/weekly-warning
python3 install.py --dry-run          # show what would change
python3 install.py                    # option: --threshold <percent>, default 95
```

Rerun `install.py` with a new `--threshold` to change it. Native installs only
(`~/.local/share/claude/versions/`); npm installs are not covered.

## Check and uninstall

```bash
python3 patch.py --check              # each version: patched, stale or unsupported
python3 uninstall.py --dry-run
python3 uninstall.py                  # restores the stock gate, removes the hook, deletes the install dir
```

## What it changes

- `~/.local/share/claude-weekly-warning/`: `config.json` (`threshold`), `seen.json` (versions already
  handled), `warned.txt` (versions reported as unsupported).
- `~/.claude/settings.json`: one `SessionStart` hook (backed up first). It runs `patch.py` in place from
  the `tools/weekly-warning/` folder of the main checkout and is found again by that location or the
  `claude-weekly-warning` identifier; other hooks are left alone.
- `~/.local/share/claude/versions/<version>`: the one gate above, restored byte for byte on uninstall.
