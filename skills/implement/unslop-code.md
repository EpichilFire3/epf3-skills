# The code-unslop pass

Run by `implement` on its own diff before it reports (step 7), and again by `ship` with fresh
eyes. Every sensor is an existing command plus `grep`; there is no wrapper script. Findings in
the diff are fixed. Findings outside the diff are reported and filed as discovered tickets, never
fixed in passing (core rule 8).

The same table, run over a whole repo instead of a diff, is the cleanup epic generator. That run
is separate, parked work and is not started from inside a ticket.

## Setup

```bash
BASE=<the base SHA recorded in the ledger>
git diff --name-status $BASE...HEAD                         # what changed
git diff -U0 $BASE...HEAD | grep '^+' | grep -v '^+++'      # added lines only
```

Run the format, lint and type-check commands from the stack profile first. This pass starts
where the tools stop.

## Sensors

| # | Sensor | How | Threshold, and what to do |
| --- | --- | --- | --- |
| 1 | Unused exports, params, files | `npx knip` (TS); `vulture <package> --min-confidence 80` (Python). When not installed: `grep -rn "<symbol>" --include=<ext>` for each new export | zero new. An unused new symbol is deleted, not kept for later |
| 2 | Duplicate blocks | `npx jscpd --min-lines 5 <paths>` when installed; otherwise, for each new function, search the repo for its distinctive line | zero new blocks of five or more lines. A duplicate of an existing block calls the existing one (core rule 2) |
| 3 | Narration comments | added comment lines matching `added\|changed\|updated\|fixed\|removed\|previously\|now we\|this function\|as requested\|per the ticket`, and `TODO` without `#[0-9]` | zero. Delete or rewrite as a why (core rules 19, 20) |
| 4 | Step labels and banners | added comment lines that restate the next line, or that are dashes, equals signs or box characters | zero |
| 5 | Comment density delta | added comment lines divided by added code lines | over 0.2 needs a reason in the report; most diffs sit under 0.1 |
| 6 | Docstring delta | new `def` or `function` count against new docstring count | a docstring on every new function is a finding; keep those that encode a judgement call (stack profile) |
| 7 | Tiny functions | for each new function under five lines, count callers with `grep -rn "<name>(" --include=<ext>` | fewer than three callers: inline it, unless core rule 12's exceptions apply |
| 8 | Speculative names | new symbols matching `Base\|Abstract\|Manager\|Helper\|Util\|Utils\|Generic` | zero unless the second implementation is in this diff (core rule 15) |
| 9 | Long identifiers | added lines through `grep -oE '\b[A-Za-z_][A-Za-z0-9_]{30,}\b'`; eslint `id-length` with `max: 30` where configured | zero over 30; over 24 listed in the report with the reason |
| 10 | Suppressions | added lines matching `eslint-disable\|@ts-ignore\|@ts-expect-error\|noqa\|type: ignore\|as any\|as unknown as` | zero bare. A justified one names the rule and reason on the same line and is listed in the report (core rule 27) |
| 11 | Debug output | added `console\.` outside `scripts/`; added `print(` outside `scripts/` | zero |
| 12 | Loose types | added `: any\|<any>\|Any\b\|Record<string, any>\|Record<string, unknown>\|dict\[str, Any\]` | zero new at a function boundary (core rule 23) |
| 13 | Swallowing handlers | added `catch` or `except` blocks: does the block change behaviour (rethrow with cause, return a result the caller reads, log at the boundary)? | a block that only logs, only passes, or only returns a default is deleted (core rule 25) |
| 14 | New files | `git diff --name-status $BASE...HEAD | grep '^A'` | each is in the plan with the sibling copied and the existing file that was checked; any file at the repo root, any `*.md` outside `docs/` (`../ship/hooks.md`, Document paths), anything under `temp/`, `scratch/`, `.planning/` is deleted |
| 15 | Emoji and non-ASCII in code and log strings | `grep -nP '[^\x00-\x7F]' <touched files>` | zero, except data the domain requires (a currency symbol in a fixture, the middle dot in a ticket title) |
| 16 | Generated files edited by hand | the diff touches `schema.gql`, `graphql.ts`, `schema/schema.ts`, `relations.ts`, `openapi.json` | the regeneration command was run and is in the ledger; otherwise regenerate now |
| 17 | Leftovers | `git status --porcelain` | empty except the ledger directory |
| 18 | Shims | added re-exports, aliases, `deprecated` markers, `legacy` names, wrappers whose body is one call | zero unless a published contract requires it (core rule 9) |

## One command over the range

`ship` runs the pattern sensors (3, 8 to 12, 15) as one command and writes the raw output into
the review package. It marks nothing. The tool sensors (1, 2) join it only when installed.

```bash
A=$(mktemp); git diff -U0 origin/<target>...HEAD | grep '^+' | grep -v '^+++' > "$A" || [ $? -eq 1 ]
for s in 'added\|changed\|updated\|fixed\|removed\|previously\|now we\|this function\|as requested\|per the ticket' \
  'Base\|Abstract\|Manager\|Helper\|Util\|Generic' '[A-Za-z_][A-Za-z0-9_]\{30,\}' \
  'eslint-disable\|@ts-ignore\|@ts-expect-error\|noqa\|type: ignore\|as any\|as unknown as' \
  'console\.\|print(' ': any\|<any>\|Any\b\|Record<string, any>\|Record<string, unknown>' \
  '[^[:print:][:space:]]'; do echo "== $s"; grep -n -- "$s" "$A" || [ $? -eq 1 ]; done
```

Exit status 1 from a `grep` is no hits. Any other failure is the command failing to run, and
`ship` records it under `Unslop sensor hits` as it is.

## Reporting

Two lists in the ledger and the report.

```
UNSLOP #<n>
  Fixed in the diff
    - <sensor>: <what>, <path>
  Pre-existing, not touched
    - <sensor>: <what>, <path>  -> discovered #<m>
```

A sensor that could not run (tool not installed, no config) is named as not run. Never claim a
clean pass over a sensor that did not execute.
