# Gates in harness mode

Read by every gate-holding skill when `SB_RUN_ID` is set. switchboard implements `sb`. If
`sb` is not on `PATH` while `SB_RUN_ID` is set, write the ledger, then end with
`Blocked: sb missing` and `Next: none`. Never wait at a terminal nobody is watching.

## The steps, at every gate

1. **Write the ledger first**, exactly as the skill would before waiting. The ledger, not the
   transcript, is what the next run resumes from. A skill with no ledger (`minidiff`) puts what
   the next run needs into the question's `--detail-file`. The next run redoes its cheap checks.
2. **Send each question:**

   ```bash
   sb ask [--ticket <n>] --kind <behaviour|architecture|gate> --urgency <high|normal|low> \
          --title "<short title>" --question "<framing, two or three sentences>" \
          --option "a: <option, one line>" --option "b: ..." \
          --recommend <letter> --why "<the actual reason>" \
          [--detail-file <path>]        # pros and cons, synergy: anything longer
          [--round <slug>-R<k>]         # questions sent together as one round
          [--nonblocking]               # the run could carry on without the answer
   ```

   `--ticket` defaults to `$SB_TICKET`, here and in every `sb` command. Leave it out in a run
   that has no ticket, and the question attaches to the run. `sb ask` prints the question id
   (`qid`). Keep the skill's own wording: the options, the recommendation and the trade-offs go
   out as the skill would show them in a terminal.
   Urgency: `high` only when work stops on every branch until it is answered; `normal` by
   default; `low` for anything the daily digest can carry.
3. **Record what was decided without asking.** Each minor decision, ruled as the skill rules
   them, becomes one `sb decide "<decision>. Chose <X> because <why>."` line. The
   owner can overturn it from the digest.
4. **Park:** `sb status blocked`. Use `progress` instead if every question was
   `--nonblocking` and the work goes on.
5. **End** with `Gate: <qids>` (blocking questions only) and `Next: none` (see SKILL.md, The
   final lines). A round's questions can mix kinds. The kind travels with each question, not on
   the `Gate:` line. A run whose questions were all `--nonblocking` has no `Gate:` line. It
   carries on and ends with the `Next:` that applies. Their answers reach whichever run of the
   ticket comes next.

## The next run

The prompt carries an `OWNER ANSWERS` block, one entry per qid: the choice, or the owner's
words verbatim. Read the ledger, then absorb the answers. An answer may retract an earlier
decision; report the cascade as the skill normally would. Then carry on from the step after
the gate.

An answer settles its question and nothing else. `a: merge` in `OWNER ANSWERS` does not mean
"the owner typed `/ship <n> merge`". The runner types that command itself, as a run of its own,
after granting the approval.

## Approvals

For the actions SKILL.md lists under Never on its own, the harness writes an approval file
before it starts the run that acts on the answer:
`~/.switchboard/approvals/<SB_RUN_ID>/<action>`. `guard-harness.py` allows the action only when
that file exists. A run never writes approvals; `guard-harness.py` denies writes under
`~/.switchboard/`.

| Owner's answer | Run the harness starts | Approvals granted |
| --- | --- | --- |
| `ship` merge gate: `a: merge` | `/ship <n> merge` | `push-development`: the ticket branch is local and the merge is a push of `development` |
| devops production gate: yes | the devops step that asked | `production`; for a Release, also `push-development` for its promotion push |
| `to-spec` go-ahead: `a: go ahead` | `/to-tickets <spec>` as its own run | none (not guarded by a hook) |

## Per skill

| Skill | Gate | How it goes out |
| --- | --- | --- |
| `brainstorm` | each round | one `--round` group: every QUESTIONS entry is one `sb ask`, with the kind from its tag. SETTLED and MINOR DECISIONS go out as `sb decide`. SYNERGY and NOT YET SHARP go in a `--detail-file` on the first question |
| `brainstorm` | greenlight | `--kind gate`, options `a: greenlight`, `b: another round`. The coverage-sweep summary goes in `--detail-file` |
| `experiment` | gate 1, the card | `--kind gate`, options `a: approve`, `b: edit (reply with the edit)`. The card is the `--detail-file` |
| `experiment` | gate 2, the verdict | `--kind gate` with the verdict's options (a) to (d) as given |
| `diagnose` | the gate | `--kind gate`, options `a: fix now`, `b: diagnosis only`, `c: design`. The DIAGNOSIS is the `--detail-file`. `--fix` or `--diagnose-only` in the prompt answers it in advance, as it does at a terminal |
| `diagnose` | an artefact it cannot reach | `--kind gate`, the artefact named in the question; the owner replies with it or with `skip` |
| `minidiff` | its one question | the kind that fits the question |
| `wizard` | a step only the owner can do | `--kind gate`, the chunk as `--detail-file`. The owner replies `done` or pastes the output. One chunk per run |
| `ship` | review and merge | `--kind gate`, options `a: merge`, `b: hold (reply with why)`, the branch, its head SHA and the review command (`git diff origin/development...<branch>`) in the question, and the merge message as the `--detail-file`. The runner types `/ship <n> merge` only after `a`. After `b`, the ticket is parked, and nothing asks again until the owner says so |
| `ship` | held: a blocking finding survived, not a divergence | `--kind gate`, options `a: fix it (a new run works the finding, then /ship <n>)`, `b: waive it (reply with why)`, `c: park the ticket`. The findings are the `--detail-file` |
| `devops` | each production `yes` | `--kind gate --urgency high`, one question per production command, the exact command in the question |
| any | a spec divergence | `--kind gate`, options `a: addendum`, `b: superseding spec`, the divergence as `--detail-file` |
| `to-spec` | the go-ahead to `/to-tickets` | `--kind gate`, options `a: go ahead`, `b: not yet`, the spec path in the question. `/to-tickets` follows only after `a` |
| `to-spec` | regenerate, under Staleness | `--kind gate`, the skill's own choices as options |
| `clean-room` | the documenter's `needs input` | the kind that fits; the documenter's question verbatim |
| `clean-room` | sign-off, and a port-impossible stop | `--kind gate`, sign-off `a: yes`, `b: stop`; port-impossible with the skill's own choices |
