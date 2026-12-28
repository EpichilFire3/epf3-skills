# Ship, the testers

Read from `visual.md` when the audit ran on a visual change. Testers are `ui-tester` agents that use
the running app as different people would, and one more that tries to disprove what they found. What
survives is reported. It never enters the merge gate, starts a fix wave or becomes a ticket, and no
command starts testers alone.

**Once per ticket.** They run at step 6, beside the reviewers, and never again: not after a fix
wave, not in a re-review, and not in a later run whose ledger already has a `Testers:` line, which
is reported as it stands. No Preview command, or an audit that did not run: no testers.

## Which screens, how many

Match the diff to the rows of the design doc's Screens table: the routes whose pages or components
the diff touches. No row matches (a new screen with no row yet, a stylesheet every screen shares, no
table): no tester runs, and the line is `Testers: not run: no Screens row for this change`.

| The change | Testers (persona) |
| --- | --- |
| an existing screen | one: first-timer |
| a new screen or flow (the diff adds its row or its route) | three: first-timer, odd input, back-and-reload |

## Run them

The run folder is `.epf3/ship/<n>.testers/` in the main checkout, never inside `<n>.visual/`, which
step 13 removes. Start the server as a background command, then wait for it:

```
python3 <skill dir>/../ship/tester.py serve --preview "<the Preview command value>" --run <run folder> --repo <the ticket's worktree>
python3 <skill dir>/../ship/tester.py wait --run <run folder>
```

The server checks the laptop's real memory and disk before it starts the preview, holds one machine
slot and one browser, and refuses every address that is not local. `wait` exiting 2 prints the
reason: `Testers: not run: <reason>`.

Dispatch the testers in one message with the reviewers, at most three at once, no model named:

```
Agent(
  subagent_type: ui-tester,
  description:   "Ship tester #<n> <persona>",
  prompt:        Role: tester
                 Script: <absolute path to tester.py>
                 Run: <absolute path to the run folder>
                 Name: t1 | t2 | t3
                 Persona: <persona>
                 Screens: <route and purpose of each matched row>
)
```

Nothing about the diff or the code goes in. When every tester has returned and at least one finding
exists, dispatch one more with `Role: check`, `Name: check` and `Findings:` their findings verbatim.
A finding it marks `disproved` is dropped and not reported.

A tester or the checker that errors, returns no block or has not returned in 15 minutes is not sent
again: the line is `Testers: not run: <reason>`, unchecked findings are not reported, and the ticket
is not held. A missing `ui-tester` agent is the same, naming the gap.

Then stop the server, before any fix wave (a suite needs the slot):
`python3 <skill dir>/../ship/tester.py stop --run <run folder>`.

## Record and report

The ledger takes every block verbatim and one line, `Testers: <k> broke, <k> confusing` or
`Testers: not run: <reason>`. The report puts it under the Visual line, with the two lists when
anything survived:

```
             Testers: <k> broke, <k> confusing | not run: <reason>
             Broke      <what>. Steps: <steps>. Shot: <path>
             Confusing  <what>. Steps: <steps>. Shot: <path>
```

The user picks which go to `/diagnose`. With no surviving finding, remove the run folder; with one,
it stays so the screenshots can be opened.
