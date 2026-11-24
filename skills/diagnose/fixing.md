# Fixing

Where the fix goes, how big it is, how it is applied, and what the commit says. Read by the
`debugger` for the plan (`investigate.md` step 7) and for the Fix dispatch, by `diagnose` for the
commit, and by `ship-reviewer` on the Fix axis as the standard it judges against.

## The layer

The fix goes where valid state first became invalid: the defect site the trace found, not the
frame that threw. When every variant breaks one invariant, the fix goes at the layer that owns that
invariant (a constructor, a validator, an API boundary, a type), so no caller can reach the bad
state.

Before changing code there, read why it is the way it is: its comments, its history
(`git log -L`), and its ticket. A fix that removes something deliberate is a design question.

## Size classes

The plan names one.

| Class | What changes | Use when |
| --- | --- | --- |
| `point` | the defect site | one site, no variants |
| `class` | the defect and every same-cause variant at the same layer, in one commit | variants exist and the whole change stays inside the budget |
| `prepare` | a behaviour-preserving refactor commit that makes the fix small, then the fix | the natural fix is awkward in the current shape |
| `guard` | validation at other layers, added after the source fix | the pattern sits in three or more places, or the bug was catastrophic in production |
| `design` | nothing yet | a design signal below holds |

**The budget** is `implement`'s: 500 changed lines and 10 files, generated files excluded. A `class`
fix that would go over it is a design signal, not a bigger commit.

**A guard is never the fix.** A null check, a try/except or a default that makes the failure
disappear where it surfaced is a symptom fix: the bad state still exists, and the next reader
meets it. Guards come after the source is fixed, and only on the `guard` trigger. A workaround that
needs a paragraph of comment to justify it means the code is wrong.

**Design signals.** When any one of these holds, the plan says `design`:

- The hypotheses kept landing in different subsystems.
- The same edit is needed at many call sites: the invariant has no single enforcement point.
- A `class` fix would go over the budget.
- The fix reverses a deliberate invariant, an intended behaviour that a test asserts, or a comment
  that explains why the code is that way.
- Every candidate fix works around an assumption that no longer holds.
- Three fixes have failed.

Size alone is not a design problem. A large, correct `class` fix inside the budget is fine.

**A tactical fix** alongside `design` is made only when the user asks for it at the gate. It
carries a one-line comment at the site naming the follow-up ticket, and that ticket is filed in the
same run.

## Applying it

The Fix dispatch works in the worktree, on the plan the gate approved.

- **The root cause and nothing else.** No drive-by refactors, formatting or cleanup. Those are
  other commits, and usually other tickets. A `prepare` refactor is its own step, done first,
  changing no behaviour.
- **The tests from the diagnosis are frozen.** `diagnose` recorded their hashes. A change fails the
  check and is reverted.
- **Follow the code standard.** `../implement/profiles/core.md` and the stack profile, the same
  standard every other change in these repos meets. Read the two nearest siblings before adding a
  file.
- **An encoded lesson,** when the plan carries one because `docs/MISTAKES.md` records a second
  sighting: the lint rule, type, helper or check goes into this fix, at the strongest rung that
  works (`mistakes.md`).
- **Run** the regression test (green), the loop (green), and the focused tests of the modules you
  touched. The radius run and the wide run are `diagnose`'s job, once, on the commit (step 8).
- **A failed fix** means the hypothesis was wrong or incomplete. Say which evidence shows it, mark
  the hypothesis ruled out in the ledger, and form a new one with its own prediction, never a
  variation of the same theory. The third failure is a design signal.

## The commit

One commit holds the regression test, the fix, the `docs/MISTAKES.md` change and any guideline change.
A `prepare` refactor is its own commit before it. Never a separate commit with a failing test,
because a red commit breaks `git bisect` for the next person. Shape and staging are per
`../ship/commits.md`.

```
fix(<scope>): <what now behaves as the spec says>

Root cause: <defect> at <path>:<symbol>. <the bad state it produced>,
which surfaced as <the logged failure>.
Expected: <spec slug> <Behaviour|Failure> <n>, "<short quote>". Actual:
<what ran>.
Why this fix: <why this layer and this size>. Variants: <k fixed here |
none found for <pattern>>; <#m filed | none filed>.
Origin: <class>. <which spec item, criterion or instruction let it in>.
Escaped: <why tests and review missed it>.

Fixes: <sha12> ("<subject of the introducing commit>")
Refs: #<the ticket whose work introduced it>
Closes: #<this bug ticket>
Co-Authored-By: <as the project requires>
```

A filled-in example:

```
fix(kpi): count a resent page once in the monthly total

Root cause: PageTotals.sum at src/kpi/page-totals.service.ts adds every
extraction row. A resend writes a second row for the same page, so the
monthly total counts it twice, which surfaced as the August total
exceeding billed pages in the KPI export log.
Expected: kpi-baseline Behaviour 4, "a resent page counts once".
Actual: counted once per extraction.
Why this fix: the total is keyed on the page where it is computed, the
one place every report reads it from; both readers of the raw rows were
checked and already dedupe. Variants: none found for sums over
extraction rows; none filed.
Origin: ticket gap. KB-03's criteria covered first extractions only.
Escaped: the suite seeds one extraction per page.

Fixes: 3f9c1e0a7b2d ("feat(kpi): monthly page totals")
Refs: #31
Closes: #58
Co-Authored-By: <as the project requires>
```

- **Subject** in the repo's style (`../ship/commits.md`, The message). In a sentence-style repo:
  "Count a resent page once in the monthly total". It names what works now, not what broke.
- **Body lines** in this order, each a line or two, wrapped at 72. A line with nothing to say still
  appears, reading `none`, so that `git log --grep '^Origin: guideline'` finds every one.
- **`Fixes:`** is the kernel format: at least 12 hex characters, then the subject in `("...")`. Get
  it from `git log -1 --abbrev=12 --format='Fixes: %h ("%s")' <sha>`.
  - **Never an issue number.** GitHub reads "Fixes" as a closing keyword, colon or not, so
    `Fixes: #412` would close issue 412.
  - With no proven commit, write `Fixes: unknown (omission)`, `Fixes: unknown (pre-history)` or
    `Fixes: unknown (not bisectable)`. A blame candidate the loop could not verify is
    `unknown (not bisectable)`, with the candidate named on the `Origin` line.
  - The `fixes-trailer` commit-msg hook in `../ship/hooks/` enforces this form.
- **`Refs: #<orig>`** puts the fix on the introducing ticket's timeline without writing to that
  ticket and without closing anything. Leave it out when the origin is `none (pre-tracking)`.
- **`Closes: #<n>`** is this bug ticket, per `github.md`.
