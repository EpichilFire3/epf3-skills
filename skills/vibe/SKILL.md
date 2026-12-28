---
name: vibe
description: "Vibe mode for one session, in a project with no epf3 setup: the code and UI rules as advice, and two hard stops, a commit that holds a secret and a force-push over main. No ticket, lane or commit format, and nothing is left in the project."
disable-model-invocation: true
hooks:
  PreToolUse:
    - matcher: "Bash"
      hooks:
        - type: command
          command: '"{python}" "{checkout}/skills/vibe/vibe.py" guard || true'
---

<!-- epf3 (setup-skills): written by setup.py from {checkout}/skills/vibe/SKILL.md -->

# Vibe mode

Run this in the project, and follow what it prints:

    "{python}" "{checkout}/skills/vibe/vibe.py" session

It either turns vibe mode on for this session, with the rules as advice, or says why nothing
changes. Tell the user which, in one or two lines. Install nothing and write no file for it.
