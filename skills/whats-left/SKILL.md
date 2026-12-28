---
name: whats-left
description: "Say what is left and what comes next, from the status board's open items, the run ledgers and the open tickets. Use when the user asks \"what's left\", \"what's next\", \"what is blocked on me\" or \"where are we\"."
---

# What's left

One answer: what waits on the user, what is unfinished, what comes next. Read only; nothing is
started, closed or edited.

## Sources

Read all three, in this order.

1. **Open items.** `~/.local/share/claude-status-board/config.json` names the board's reader. Run
   `python3 <reader> list`, the same reading the panel shows, so both list the same items: `blocked`
   holds a row per session with its open items, `working` the sessions still at work, `skipped` the
   records it could not read. With no config file, or a reader that fails, say first that you cannot
   see open items (the status board is not installed: `/setup-tools status-board`, or the error),
   and answer from the other two. Never reconstruct open items from transcripts.
2. **Run ledgers.** The `.md` files directly under each `.epf3/<stage>/` folder of this repo. The
   `Status:` near the top says what is unfinished; a report's `Noticed` and `Next:` lines say what
   was left.
3. **Open tickets.** `gh issue list --state open --limit 100 --json number,title,labels`. Without a
   GitHub remote, say so and leave tickets out.

## The answer

In this order, leaving out a part with nothing in it:

1. **Blocked on you.** Every open item of every row, none summarised away, under its project and
   session title, with its options.
2. **Still running.** The sessions at work.
3. **Unfinished here.** Ledgers that are not done, and open tickets: what is blocked and by what.
4. **Next.** The one thing to do first, and the command that does it.

State the number of skipped records when it is not zero.

- Name a session by its title, never by its ID.
- While background work you started for this answer is unfinished, do not answer yet. Give one full
  answer when it has ended.
- When the answer asks the user something, end it with the "Open for you" block as the user's
  instructions shape it.
