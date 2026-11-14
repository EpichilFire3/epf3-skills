# The code-unslop pass

Run by `implement` on its own diff before it reports (step 7). `ship` runs the same sensors as one
command over the range (below) and hands the raw hits to the Standards reviewer; it fixes and marks
nothing. Every sensor is an existing command plus `grep`; there is no wrapper script. Findings in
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

`ship` runs every sensor in the table, each as its row defines it, as the one command below. It
writes the raw output into the review package and marks nothing: rows whose How needs judgement (4,
5, 6, 7, 13, 18) contribute their raw material (the added comment lines, the counts, the new
functions with their caller counts, the `catch` and `except` lines, the re-export and shim lines),
and the Standards reviewer rules on every hit. Rows 1 and 2 run the tool when it is installed and
the row's own fallback when it is not. Every hit carries `path:line` in the new file, so a row's
scope (`scripts/`, comment lines, code and log strings) can be applied. A row with no hits prints
nothing, and a run with no hits at all prints `none`.

```bash
R='origin/<target>...HEAD'   # the range: ship's step 8 passes <reviewed sha>..HEAD
set -eEuo pipefail; shopt -s inherit_errexit
trap 'echo "SENSOR RUN FAILED (exit $?, line $LINENO)"; exit 1' ERR
ADDED=$(git diff -U0 "$R" | awk '/^\+\+\+ /{f=substr($0,7);next} /^@@/{match($0,/\+[0-9]+/);n=substr($0,RSTART+1,RLENGTH-1);next} /^\+/{print f":"n":"substr($0,2);n++}')
FILES=$(git diff --name-only --diff-filter=d "$R")
P='^[^:]+:[0-9]+:'; C="$P[[:space:]]*(//|#|/\*|\*|<!--)"
OUT=''
hit()  { printf '%s\n' "$ADDED" | grep -E -- "$1" || [ $? -eq 1 ]; }
drop() { grep -Ev -- "$1" || [ $? -eq 1 ]; }
cnt()  { awk 'NF{n++} END{print n+0}'; }
row()  { [ -z "$2" ] || OUT+="== $1"$'\n'"${2%$'\n'}"$'\n'; }

FNS=$(hit "$P[[:space:]]*(export )?(async )?(function|def) |$P.*(const|let) [A-Za-z0-9_]+ = (async )?\(")
EXPS=$(hit "$P(export (default )?(async )?(function|class|const|let|var|type|interface|enum) |def [A-Za-z]|class [A-Za-z])")
o1=''; o2=''; o7=''
if [ -x node_modules/.bin/knip ]; then o1=$(node_modules/.bin/knip || [ $? -eq 1 ])
elif PY=$(grep -E '\.py$' <<<"$FILES" || [ $? -eq 1 ]); [ -n "$PY" ] && command -v vulture >/dev/null; then
  o1=$(vulture $PY --min-confidence 80 || [ $? -eq 3 ])
else
  while IFS= read -r rec; do [ -n "$rec" ] || continue
    [[ ${rec#*:*:} =~ (function|class|const|let|var|type|interface|enum|def)[[:space:]]+([A-Za-z0-9_]+) ]] || continue
    n=$({ git grep -nwF -e "${BASH_REMATCH[2]}" || [ $? -eq 1 ]; } | wc -l)
    o1+="${rec%%:*}:$(cut -d: -f2 <<<"$rec") ${BASH_REMATCH[2]}: $n references in the repo, the definition included"$'\n'
  done <<<"$EXPS"
fi
row '1 unused exports, params, files' "$o1"
if [ -x node_modules/.bin/jscpd ]; then o2=$(node_modules/.bin/jscpd --min-lines 5 --silent $FILES)
else
  while IFS= read -r rec; do [ -n "$rec" ] || continue
    p=${rec%%:*}; t=${rec#*:*:}; t=${t#"${t%%[![:space:]]*}"}
    [ ${#t} -ge 12 ] || continue
    d=$({ git grep -nF -e "$t" -- . ":(exclude)$p" || [ $? -eq 1 ]; } | head -3)
    [ -z "$d" ] || o2+="${rec%%:*}:$(cut -d: -f2 <<<"$rec") also elsewhere: $t"$'\n'"$d"$'\n'
  done <<<"$FNS"
fi
row '2 duplicate blocks' "$o2"
row '3 narration comments' "$(hit "$C.*(added|changed|updated|fixed|removed|previously|now we|this function|as requested|per the ticket)"; hit "$C.*TODO" | drop '#[0-9]')"
row '4 added comment lines (step labels, banners, restating)' "$(hit "$C")"
all=$(printf '%s\n' "$ADDED" | cnt); com=$(hit "$C" | cnt)
[ "$com" -eq 0 ] || row '5 comment density' "$com comment lines, $((all - com)) code lines"
fn=$(hit "$P[[:space:]]*(export )?(async )?(function|def) " | cnt); doc=$(hit '"""|/\*\*' | cnt)
[ "$fn" -eq 0 ] || row '6 docstring delta' "$fn new functions, $doc docstring openers"
while IFS= read -r rec; do [ -n "$rec" ] || continue
  t=${rec#*:*:}
  [[ $t =~ (function|def)[[:space:]]+([A-Za-z0-9_]+) || $t =~ ([A-Za-z0-9_]+)[[:space:]]*=[[:space:]]*(async )?\( ]] || continue
  nm=${BASH_REMATCH[2]:-}; [[ $t =~ ([A-Za-z0-9_]+)[[:space:]]*=[[:space:]]*(async )?\( ]] && nm=${BASH_REMATCH[1]}
  n=$({ git grep -nF -e "$nm(" || [ $? -eq 1 ]; } | wc -l)
  o7+="${rec%%:*}:$(cut -d: -f2 <<<"$rec") $nm: $n lines with '$nm(' in the repo, the definition included"$'\n'
done <<<"$FNS"
row '7 new functions with caller counts' "$o7"
row '8 speculative names' "$(hit "$P.*(class|interface|type|enum|function|def|const|let|var)[[:space:]]+[A-Za-z0-9_]*(Base|Abstract|Manager|Helper|Util|Utils|Generic)")"
row '9 long identifiers' "$(hit "$P.*[A-Za-z_][A-Za-z0-9_]{30,}")"
row '10 suppressions' "$(hit "$P.*(eslint-disable|@ts-ignore|@ts-expect-error|noqa|type: ignore|as any|as unknown as)")"
row '11 debug output outside scripts/' "$(hit "$P.*(console\.|print\()" | drop '^(.*/)?scripts/')"
row '12 loose types' "$(hit "$P.*(: any|<any>|Any\b|Record<string, any>|Record<string, unknown>|dict\[str, Any\])")"
row '13 catch and except blocks' "$(hit "$P.*(catch|except)\b")"
row '14 new files' "$(git diff --name-status "$R" | { grep '^A' || [ $? -eq 1 ]; })"
row '15 non-ASCII in touched files' "$( [ -z "$FILES" ] || xargs -d '\n' grep -nHP '[^\x00-\x7F]' <<<"$FILES" || [ $? -eq 1 ])"
row '16 generated files touched' "$({ grep -E '(^|/)(schema\.gql|graphql\.ts|schema/schema\.ts|relations\.ts|openapi\.json)$' <<<"$FILES" || [ $? -eq 1 ]; })"
row '17 leftovers' "$(git status --porcelain)"
row '18 shims' "$(hit "$P.*(export \* from|export \{[^}]*\} from|deprecated|legacy)|${P}[[:space:]]*export (const|type) [A-Za-z0-9_]+ = [A-Za-z0-9_.]+;?$")"
printf '%s' "${OUT:-none}"; echo
```

The first line is the range: `origin/<target>...HEAD` for the branch, and `<reviewed sha>..HEAD`
in `ship`'s re-check after a fix wave. Output is held until the end and no scratch file is
written. Any command failing stops the run with one `SENSOR RUN FAILED` line and no hits: a failing
`git diff` or `grep` is a failed run, never an empty one. `ship` writes the output, or that line,
to `.ship/<n>.sensors`.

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
