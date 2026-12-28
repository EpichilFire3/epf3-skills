---
name: ui-change
description: "Turns a vague request about how something looks, reads or is built into a named change and says which, and builds several working versions of one screen to pick from. Use when the user says things like 'make it cleaner', 'make it pop', 'it feels cluttered', 'make this more modern', 'make the code more robust', or asks for a few versions, variants, options or layouts of a screen."
---

# A vague request, or a choice between versions

## Name the change

"Make it cleaner" is not a task until it names what moves. Before editing:

1. Look at the thing itself (the screen, or the code), not only the request.
2. Read `words.md`, next to this file, and pick the one or two terms that fit what is wrong.
3. Say in the reply which change you took it to mean, in plain words with the thing it touches:
   "I took cleaner to mean fewer type sizes (five down to three) and more space between the groups
   than inside them." A term from the guide is explained the first time it is used.
4. Make that change. When two readings would end in clearly different work, name both and ask.

A change to a screen follows the visual profile
(`../implement/profiles/frontend-visual.md`), and motion follows `../implement/profiles/motion.md`.
How the change is delivered (a ticket, `minidiff`) is unchanged by this skill.

## Several versions

When the user asks for versions of a screen, or before a large redesign, read `variants.md`, next
to this file.
