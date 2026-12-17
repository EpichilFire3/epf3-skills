# Ship, the Visual axis

Read from `SKILL.md` (steps 5 to 9 and 13, the merge gate and the report) when the ticket's diff is a
visual change, whatever the repo declares, and not before. A diff that is not one has no Visual
axis: `SKILL.md` writes its Visual line (`not run: not a visual change`) and this file is not read.

The axis has two halves with different weight. The **audit** measures, and what it measures is
evidence like a suite run: a measured finding blocks like a lint failure. The **visual reviewer**
judges the screenshots, and what it says never blocks.

## Is it a visual change, and can it run

The diff decides, by the files it touches, never by a field on the ticket:
`git diff --name-only origin/<target>...HEAD` names a component file (`.tsx`, `.jsx`, `.vue`,
`.svelte`, `.astro`), markup (`.html`) or a stylesheet (`.css`, `.scss`, `.sass`, `.less`). A diff
whose only such file holds a hook and no markup counts too: the audit runs all the same.

The preview command is the `Preview command:` line of the repo's `## Agent workflow` block in
`CLAUDE.md`: `- Preview command: <command that serves the UI>, then <the URL it serves>`. A visual
change in a repo without that line gets no audit and no visual reviewer; the Visual line reads
`not run: no Preview command`, and the merge gate is decided without the Visual axis.

## The visual folder

`.epf3/ship/<n>.visual/`, in the main checkout (`SKILL.md`, Where ship files go), made before the
audit runs. The audit writes only there: its report, every tile and the blurred copies. Ship runs
its own audit whatever the implementer reported: the implementer's report is a claim, and its own
audit output is in a folder ship never reads.

## Run the audit

Step 5, after the suite, as one of the named checks. The command, from the ticket's worktree:

```
python3 <skill dir>/../ship/visual-audit.py --preview "<the value of the Preview command line>" --out <the ticket's visual folder> --repo <the ticket's worktree>
```

`<skill dir>` is this skill's folder. `--preview` takes the value of the `Preview command:` line,
the command, then the URL it serves; `--out` is the visual folder above, in the main checkout;
`--repo` is the ticket's worktree, never the main checkout, so the audit renders the branch and
reads its `docs/DESIGN.md` (the Screens, Tokens and Audit exceptions tables). The script runs
through `epf3-slot` as a heavy command and stops the preview it started, so ship starts and stops
nothing itself. Give it a timeout of ten minutes, and record the command and its summary line in
the ledger.

Exit codes: **0** the audit ran and found nothing, **1** it ran and the report holds measured
findings (below), **2** it could not run: the Visual axis is `not run` (below), with the reason
from the audit's output.

The audit reports in three kinds of line:

- **Measured**: every `<check> <selector> measured <value> expected <set or limit> <tile>` line
  outside the stress section, a screen that failed to load and a state reported as not reached
  included. A finding that matched an audit exception row is not measured: it is counted as an
  exception.
- **Advisory**: "spacing scale not locked" is a setting of the repo, not a fault of the diff, and
  it is reported, not routed.
- **Stress**: the stress section's findings. They appear in the report and hold nothing.

The audit is not on the `Checks passed:` line and is never reused on resume: it runs again in every
run that reaches step 5 and after every fix wave (Re-check, below), because the suite history's
reuse by tree is not extended to it (a second reuse rule is machinery for a one-minute check).

**The Visual axis is `not run`** when the audit exits 2: a declared preview command exits, does
not answer its URL within 90 seconds, or has no browser to render in. The audit says which in its output; the Visual
line reads `not run: <that reason>`, and the ticket is **held**: the merge gate needs the axis when
the repo opted in. The `blocked` comment names the reason. A later `/ship <n>` runs the audit again.

## Findings and the fix waves

A measured finding is a `CODE` finding that no axis raised, so it rides a **static fix wave**
(`SKILL.md`, step 8, Static failures): when a review fix wave goes out, it rides in that wave, and
otherwise it goes out alone, with no re-review. The `Findings` block names the audit's report line
verbatim, and the dispatch is the one every static fix wave is. The re-check after any fix wave
runs the audit again whenever the Visual axis ran, whichever files the wave touched (a token theme
file or a helper can fix a measured finding too), and the findings still open go in the next wave.
The five fix waves of `SKILL.md` are the cap: a measured finding still open when they are spent
**holds** the ticket, and the report names the check.

An **audit exception** is the only way to accept a measured finding. A diff that adds an exception
row to the design doc is judged as code by the Standards axis: the narrowest selector, the check and
a reason that holds. Ship neither adds an exception nor dismisses a measured finding.

Stress findings and the advisory line change nothing about the gate. They go in the report, under
the Visual line, and in no fix wave.

## The visual reviewer

Dispatched once per ship run, at step 6, at the same time as the Standards and Spec axes, and only
when the audit ran and produced a report. `reviewer-prompt.md` has its payload. It is never part of
a re-review, a second review fix wave or the target-moved variant, and no model is named: the agent
pins `opus`, and no model-table row applies to it.

The block goes to the ledger verbatim and its findings are **advisory**: no review fix wave, no
re-review, no `SPEC` or `TEST` route. A finding that names a missing Screens row is for the
user to add; ship adds nothing and routes nothing.

A dispatch that errors, times out or returns no `VISUAL REVIEW` block is sent once more, fresh.
When that also fails, the review is `not run`, which holds nothing. A block whose Status is
`blocked` (a missing report, tile folder or design doc) is an answer, not a failed dispatch: it is
not sent again, the review reads `not run: <the reason>`, and nothing is held.

## The merge gate and the Visual line

The Visual axis adds two conditions to the merge gate, and only in a repo with a Preview command
on a visual change: the audit ran, and no measured finding is open. The visual reviewer's findings
and the stress findings are never conditions. Every run, merged or held, writes the line:

```
Visual  audit <k> findings, <e> exceptions | review <k> advisory | not run: <reason>
```

`<k>` after `audit` is the measured findings still open at the end of the run, `<e>` the findings
the exception rows accepted, and `<k>` after `review` the visual reviewer's findings. A run whose
audit ran writes the first two parts, with `review not run` in place of the second when the
reviewer returned no block; a run whose audit did not run writes `not run: <reason>`, the reason
being `no Preview command`, `not a visual change`, or what the audit said when a declared preview
failed. The stress findings follow the line as `Visual notes`, one per line.

## After the merge

Step 13 removes the folder with the ticket's other derived ship files. A held ticket keeps it, so
the next run and the user can read the tiles; the ship ledger stays either way.
