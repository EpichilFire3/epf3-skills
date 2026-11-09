---
name: skill-feedback
description: "File a concern about the epf3 skills, agents or hooks as an issue on the epf3-skills repo: a skill that misbehaved, a gate that got in the way, a rule that is wrong, a missing lane. Takes the concern in the user's words, adds what the session shows (which skill, what it did, what was expected, the evidence, the versions), redacts it, and files it with gh, or comments on an open issue that already covers it. Use when the user types /skill-feedback."
disable-model-invocation: true
---

# Feedback

`/skill-feedback <concern>` turns a complaint about the pipeline into a ticket on the repo the skills
live in, so it gets fixed there once instead of worked around in every session. The user's words
are the core of it. What the agent adds is what the user would otherwise have to dig up: which
piece misbehaved, what it did, and the evidence from this session.

It asks at most one question, and only when there is no concern to file: nothing after the
command and nothing in the conversation the user was unhappy about. Typing `/skill-feedback` is the
go-ahead to file, so it does not ask before writing.

## 1. Find the skills repo

The skill is linked into this repo from the `epf3-skills` checkout, so the checkout is two
levels above this file's real path:

```bash
S=$(cd "$(dirname "$(readlink -f <this skill's directory>/SKILL.md)")/../.." && pwd)
git -C "$S" remote get-url origin
```

The issue goes to the `owner/name` of that origin. Never to the repo this session is in, and
never to a repo picked from memory or by name, even `EpichilFire3/epf3-skills`: a fork or a
renamed repo answers to a guessed name. If the checkout has no GitHub origin, or `gh repo view <owner/name>` fails,
stop and say which, with the path found.

## 2. Gather

From the conversation and the checkout, never from memory:

| Field | Where from |
| --- | --- |
| Concern | the text after `/skill-feedback` on its line, verbatim, and the free-text lines under it up to the next line that starts with a slash command. None: the thing the user last objected to in this session, quoted |
| Piece | the skill, agent or hook it is about (`ship`, `test-author`, `guard-git.py`). Several: the one that acted first, the rest named in the body. None identifiable: `pipeline` |
| Kind | `bug` (it did something wrong or broke), `friction` (it worked but cost the user time), `gap` (no lane or rule for this), `rule` (a rule it follows is wrong) |
| Ran as | the command or request that started it, as typed |
| Expected, got | one line each. Expected is the user's, got is what the transcript shows |
| Evidence | the few lines of output, error or skill text that show it. Quote the skill's own rule when the complaint is about a rule, with its file and heading |
| Where | this repo's `nameWithOwner` and branch |
| Versions | `git -C "$S" rev-parse --short=12 HEAD`; how far behind: `git -C "$S" fetch -q origin && git -C "$S" rev-list --count HEAD..@{u}`; `claude --version`; the OS |

If the checkout is behind and the pulled commits touch the piece in question
(`git -C "$S" log --oneline HEAD..@{u} -- skills/<piece> agents/<piece>.md`), say so in the body and
in the report: it may already be fixed, and `/sync-skills` pulls it. File anyway; the user asked.

## 3. Redact

The skills repo may be public, and it is read without the product repo beside it. Before
anything goes into a body:

- Secrets, tokens, keys, passwords, connection strings, cookie and auth header values: replace
  with `<redacted>`.
- Customer and personal data (names, emails, phone numbers, order or invoice details): replace
  with a placeholder of the same shape.
- Home paths: `~/...`. Product code: at most the few lines the evidence needs; name the symbol
  and file otherwise.

## 4. Find a duplicate

```bash
gh issue list -R <owner/name> --state open --limit 500 --json number,title,body \
  --jq '[.[] | select(.body | contains("epf3:feedback piece=<piece> ")) | {number, title}]'
```

Read the bodies of the ones whose titles are close. Same piece and the same problem: comment on
that issue instead of opening a new one, with the concern, ran as, evidence, where and versions of
this occurrence. Close but different: open a new issue and link the other with `See #<n>.`

## 5. File

One `gh` write per step, bodies through `--body-file` from a quoted heredoc, per
`../manage-tickets/github.md`, Writes.

Labels: `feedback` on every one, created only when the repo lacks it, never with `--force`:

```bash
gh label list -R <owner/name> --limit 200 --json name --jq '.[].name'
gh label create feedback -R <owner/name> --color BFD4F2 --description "Filed with /skill-feedback from a session using the skills"
```

Kind `bug` also gets `bug` when the repo has it. No other labels, no assignee, no milestone.

Title: `<piece>: <the concern, as a statement>`, under 72 characters, plain ASCII. For example
`ship: fix wave re-runs the whole suite for a one-line change`.

Body:

````markdown
<!-- epf3:feedback piece=<piece> kind=<kind> -->
> *AI agent: skill-feedback | <repo nameWithOwner> | <branch>*

## Concern

> <the user's words, verbatim>

## What happened

- Ran as: `<command or request>`
- Expected: <one line>
- Got: <one line>

## Evidence

```text
<the lines that show it, redacted>
```

<the rule quoted, with file and heading, when the concern is about a rule>

## Where

- Repo: <nameWithOwner>, branch `<branch>`
- epf3-skills: `<sha12>`, <up to date | N commits behind, and whether they touch this piece>
- Claude Code <version>, <OS>
````

Add `## Possible fix` at the end only when the session makes a fix evident, opening with
`The agent's guess, not the user's:`. Leave it out otherwise.

```bash
gh issue create -R <owner/name> --title "<title>" --label feedback[,bug] --body-file <f>
```

A duplicate gets `gh issue comment <n> -R <owner/name> --body-file <f>`, with the same marker
line swapped for `<!-- epf3:comment kind=feedback -->`.

Check the URL `gh` prints names `<owner/name>`, then read it back:
`gh issue view <n> -R <owner/name> --json title,labels,body`.

## Report

Two to four lines: the issue URL, new or a comment on an existing one, the title, and the
behind-and-touched note from step 2 when it applies. Nothing else; the body is on GitHub.

## Rules

- **The user's words stay the user's.** The concern is quoted verbatim, never softened or
  reworded. Everything the agent adds is labelled as the agent's.
- **Only the skills repo.** Never file on the product repo this session is in, and never touch an
  issue there.
- **Redact before writing.** A secret in an issue body is leaked even after an edit: the edit
  history keeps it.
- **One concern per issue.** Two unrelated concerns in one `/skill-feedback` are two issues.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes.
