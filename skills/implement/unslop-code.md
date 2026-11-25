# The code-unslop pass

Run by `implement` on its own diff before it reports (`worker.md` step 7). `ship` runs the same sensors as one
command over the range (below) and hands the raw hits to the Standards reviewer; it fixes and marks
nothing. Every sensor is an existing command plus `grep`; there is no wrapper script. Findings in
the diff are fixed. Findings outside the diff are folded in when tiny, else reported as Noticed
(`../manage-tickets/SKILL.md`, Discovered work), never filed.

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

`ship` runs every sensor in the table, each as its row defines it, as the one command below. The
raw output goes into the review package, and `ship` marks nothing: rows whose How needs judgement (4,
5, 6, 7, 13, 18) contribute their raw material (the added comment lines, the counts, the new
functions with their caller counts, the `catch` and `except` lines, the re-export and shim lines),
and the Standards reviewer rules on every hit. Rows 1 and 2 run the tool when it is installed and
the row's own fallback when it is not. Every hit carries `path:line` in the new file, so a row's
scope (`scripts/`, comment lines, code and log strings) can be applied. A row with no hits prints
nothing, and a run with no hits at all prints `none`.

```bash
R='origin/<target>...HEAD'   # the range: reviewer-prompt.md, Re-review, passes <reviewed sha>..HEAD
SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"   # the main checkout's, from any worktree
(
set -eEuo pipefail; shopt -s inherit_errexit
trap 'e=$?; echo "SENSOR RUN FAILED (exit $e, line $LINENO)"; exit $e' ERR
ADDED=$(git diff -U0 "$R" | awk '/^\+\+\+ /{f=substr($0,7);next} /^@@/{match($0,/\+[0-9]+/);n=substr($0,RSTART+1,RLENGTH-1);next} /^\+/{print f":"n":"substr($0,2);n++}')
FILES=$(git diff --name-only --diff-filter=d "$R")
P='^[^:]+:[0-9]+:'; K='^[^:]+\.(ts|tsx|js|jsx|mjs|cjs|py|sh|ya?ml|toml):[0-9]+:'; C="$K[[:space:]]*(//|#|/\*|\*)"
hit()  { printf '%s\n' "$ADDED" | grep -E -- "$1" || [ $? -eq 1 ]; }
drop() { grep -Ev -- "$1" || [ $? -eq 1 ]; }
cnt()  { awk 'NF{n++} END{print n+0}'; }
row()  { local o; o=$(cat); [ -z "$o" ] || printf '== %s\n%s\n' "$1" "$o"; }
FNS=$(hit "$P[[:space:]]*(export )?(async )?(function|def) |$P.*(const|let) [A-Za-z0-9_]+ = (async )?\(")
EXPS=$(hit "$P(export (default )?(async )?(function|class|const|let|var|type|interface|enum) |def [A-Za-z]|class [A-Za-z])")
PY=$(grep -E '\.py$' <<<"$FILES" || [ $? -eq 1 ])
all=$(hit "$K" | cnt); com=$(hit "$C" | cnt)
fn=$(hit "$P[[:space:]]*(export )?(async )?(function|def) " | cnt); doc=$(hit '"""|/\*\*' | cnt)
DEF='(function|class|const|let|var|type|interface|enum|def)[[:space:]]+([A-Za-z0-9_]+)'
CALL='(function|def)[[:space:]]+([A-Za-z0-9_]+)|([A-Za-z0-9_]+)[[:space:]]*=[[:space:]]*(async )?\('
OUT=$(
if [ -x node_modules/.bin/knip ]; then node_modules/.bin/knip || [ $? -eq 1 ]
elif [ -n "$PY" ] && command -v vulture >/dev/null; then vulture $PY --min-confidence 80 || [ $? -eq 3 ]
else
  while IFS=: read -r p l t; do [[ $t =~ $DEF ]] || continue
    n=$({ git grep -nwF -e "${BASH_REMATCH[2]}" || [ $? -eq 1 ]; } | wc -l)
    echo "$p:$l ${BASH_REMATCH[2]}: $n references in the repo, the definition included"
  done <<<"$EXPS"
fi | row '1 unused exports, params, files'
if [ -x node_modules/.bin/jscpd ]; then node_modules/.bin/jscpd --min-lines 5 --silent $FILES
else
  while IFS=: read -r p l t; do t=${t#"${t%%[![:space:]]*}"}; [ ${#t} -ge 12 ] || continue
    d=$({ git grep -nF -e "$t" -- . ":(exclude)$p" || [ $? -eq 1 ]; } | awk 'NR<=3')
    [ -z "$d" ] || printf '%s:%s also elsewhere: %s\n%s\n' "$p" "$l" "$t" "$d"
  done <<<"$FNS"
fi | row '2 duplicate blocks'
{ hit "$C.*(added|changed|updated|fixed|removed|previously|now we|this function|as requested|per the ticket)"; hit "$C.*TODO" | drop '#[0-9]'; } | row '3 narration comments'
hit "$C" | row '4 added comment lines (step labels, banners, restating)'
[ "$com" -eq 0 ] || echo "$com comment lines, $((all - com)) code lines" | row '5 comment density'
[ "$fn" -eq 0 ] || echo "$fn new functions, $doc docstring openers" | row '6 docstring delta'
while IFS=: read -r p l t; do [[ $t =~ $CALL ]] || continue
  nm=${BASH_REMATCH[2]:-${BASH_REMATCH[3]}}
  n=$({ git grep -nF -e "$nm(" || [ $? -eq 1 ]; } | wc -l)
  echo "$p:$l $nm: $n lines with '$nm(' in the repo, the definition included"
done <<<"$FNS" | row '7 new functions with caller counts'
hit "$P.*(class|interface|type|enum|function|def|const|let|var)[[:space:]]+[A-Za-z0-9_]*(Base|Abstract|Manager|Helper|Util|Utils|Generic)" | row '8 speculative names'
hit "$P.*[A-Za-z_][A-Za-z0-9_]{30,}" | row '9 long identifiers'
hit "$P.*(eslint-disable|@ts-ignore|@ts-expect-error|noqa|type: ignore|as any|as unknown as)" | row '10 suppressions'
hit "$P.*(console\.|print\()" | drop '^(.*/)?scripts/' | row '11 debug output outside scripts/'
hit "$P.*(: any|<any>|Any\b|Record<string, any>|Record<string, unknown>|dict\[str, Any\])" | row '12 loose types'
hit "$P.*(catch|except)\b" | row '13 catch and except blocks'
git diff --name-status "$R" | { grep '^A' || [ $? -eq 1 ]; } | row '14 new files'
[ -z "$FILES" ] || { mapfile -t F <<<"$FILES"; grep -nHIP '[^\x00-\x7F]' -- "${F[@]}" || [ $? -eq 1 ]; } | row '15 non-ASCII in touched files'
{ grep -E '(^|/)(schema\.gql|graphql\.ts|schema/schema\.ts|relations\.ts|openapi\.json)$' <<<"$FILES" || [ $? -eq 1 ]; } | row '16 generated files touched'
git status --porcelain | drop '^.. \.(implement|implement-tests|run-tests|ship|diagnose)/' | row '17 leftovers'
hit "$P.*(export \* from|export \{[^}]*\} from|deprecated|legacy)|${P}[[:space:]]*export (const|type) [A-Za-z0-9_]+ = [A-Za-z0-9_.]+;?$" | row '18 shims'
)
printf '%s\n' "${OUT:-none}"
) > "$SHIP/<n>.sensors"
```

The first line is the range: `origin/<target>...HEAD` for the branch, and `<reviewed sha>..HEAD`
for a re-review's fix diff (`../ship/reviewer-prompt.md`, Re-review). The comment rows (3, 4, 5)
read only code files, the extensions in `K`, so markdown headings and bullets are not comments.
Row 17 drops the stage ledger directories, the row's own exception. Every row prints into one held
capture, so output is written only at the end and no scratch file is made. Any command failing,
inside a row or before one, fails that capture and writes one `SENSOR RUN FAILED` line and no hits:
a failing `git diff` or `grep` is a failed run, never an empty one. The output, or that line, goes
to the ticket's one `.epf3/ship/<n>.sensors` in the main checkout, overwritten by each run and read by
the package or fix diff written next.

## Reporting

Two lists in the ledger and the report.

```
UNSLOP #<n>
  Fixed in the diff
    - <sensor>: <what>, <path>
  Pre-existing, not touched
    - <sensor>: <what>, <path>  -> folded in | noticed
```

A sensor that could not run (tool not installed, no config) is named as not run. Never claim a
clean pass over a sensor that did not execute.
