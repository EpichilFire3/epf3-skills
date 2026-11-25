"""Ship writes its ticket files in the main checkout's ship folder, one sensor file per ticket, and
never forces a removal or a branch deletion.

Expected values come from spec epf3-root, Behaviour 9 ("Every ship step that writes a ticket's ship
files (review package, sensor output, merge message) writes them in the main checkout's working
root, whatever directory the step runs in."), Behaviour 10 ("Sensor output for a ticket is one file
per ticket in the ship working folder, overwritten on each run. Per-wave sensor files are not
written. ... the resume path, which still describes appending, is brought into line."), Behaviour
24 ("Branches are deleted with `git branch -d` only, never `-D`."), Failure 38 ("automatic cleanup
never forces a removal"), the Technical constraint ruling out "`git worktree remove --force` outside
the user-confirmed path of rule 23, `git branch -D` anywhere", and ticket #178 criteria 5, 9 and 10.

Seams: the SHIP fence of skills/ship/SKILL.md `## Ledger`, "Where ship files go.", run under bash
from a linked worktree of a temporary repo; ship's steps 6, 11, 12 and 13, reviewer-prompt.md,
moved-target.md and unslop-code.md's "One command over the range" read as text; skills/ship/resume.md;
the shell fences of the whole of skills/ship/SKILL.md for the forced commands (a prose sentence
saying "never `-D`" is not a command). The ship folder of the main checkout is
`<main>/.epf3/ship` (spec epf3-root, Behaviour 1).
"""

import os
import re

import pytest

SHIP_FOLDER = ".epf3/ship"

# A write command aimed at a `.epf3/ship/` path not written through $SHIP or an absolute prefix, so
# relative to the step's directory: a redirect, `tee` or a `-F` file argument straight onto
# `.epf3/ship/`. Prose and payload placeholder lines that merely name a ship file are not writes.
RELATIVE_WRITE_TARGET = re.compile(r"(>>?|\btee\b(\s+-a)?|\s-F)\s*[\"']?\.epf3/ship/")
SENSOR = re.compile(r"\bsensors?\b", re.IGNORECASE)
APPENDING = re.compile(r"\bappend(s|ed|ing)?\b", re.IGNORECASE)
NEGATED = re.compile(
    r"\bnot\b|\bnever\b|\bno longer\b|\binstead of\b|\brather than\b|\bnothing\b|\bno\b", re.IGNORECASE
)
WAVE_REDIRECT = re.compile(r">>?\s*\S*wave", re.IGNORECASE)
FORCED_BRANCH_DELETE = re.compile(r"\bgit branch\b[^\n]*(\s-D\b|--force\b|\s-f\b)")
FORCED_WORKTREE_REMOVE = re.compile(r"\bgit worktree remove\b[^\n]*(--force\b|\s-f\b)")

WRITING_SEAMS = [
    "step_6_review",
    "step_11_hand_over",
    "step_12_merge",
    "step_13_after_merge",
    "reviewer_prompt",
    "moved_target",
    "unslop_code_range",
]
SENSOR_SEAMS = ["resume", "step_6_review"]


def test_ship_folder_from_a_linked_worktree_is_the_main_checkouts(repo, ship_folder_fence, run_bash):
    worktree = repo.worktree("wt-ship")
    script = ship_folder_fence.replace("<n>", "42") + '\nprintf "%s\\n" "$SHIP"\n'

    done = run_bash(script, worktree)

    assert os.path.realpath(done.stdout.strip()) == str((repo.root / SHIP_FOLDER).resolve()), (
        f"stdout {done.stdout!r}, stderr {done.stderr!r}"
    )


@pytest.mark.parametrize("seam", WRITING_SEAMS, ids=WRITING_SEAMS)
def test_ship_steps_write_no_relative_ship_path(instruction_raw, fenced_lines_of, seam):
    raw = instruction_raw(seam)

    relative = [line for line in fenced_lines_of(raw) if RELATIVE_WRITE_TARGET.search(line)]

    assert (bool(raw.strip()), relative) == (True, []), f"{seam}: {relative}"


@pytest.mark.parametrize("seam", SENSOR_SEAMS, ids=SENSOR_SEAMS)
def test_ship_resume_does_not_append_sensor_output(instruction_raw, prose_sentences_of, fenced_lines_of, seam):
    raw = instruction_raw(seam)

    told = [
        sentence
        for sentence in prose_sentences_of(raw)
        if SENSOR.search(sentence) and APPENDING.search(sentence) and not NEGATED.search(sentence)
    ]
    redirected = [line for line in fenced_lines_of(raw) if ">>" in line and SENSOR.search(line)]

    assert (bool(raw.strip()), told + redirected) == (True, []), f"{seam}: {told + redirected}"


@pytest.mark.parametrize("seam", SENSOR_SEAMS, ids=SENSOR_SEAMS)
def test_ship_resume_writes_no_per_wave_sensor_file(instruction_raw, fenced_lines_of, seam):
    raw = instruction_raw(seam)

    per_wave = [line for line in fenced_lines_of(raw) if WAVE_REDIRECT.search(line)]

    assert (bool(raw.strip()), per_wave) == (True, []), f"{seam}: {per_wave}"


def test_ship_never_deletes_a_branch_with_capital_d(ship_text, fenced_lines_of):
    forced = [line for line in fenced_lines_of(ship_text) if FORCED_BRANCH_DELETE.search(line)]

    assert forced == [], forced


def test_ship_after_merge_never_forces_a_worktree_removal(ship_text, fenced_lines_of):
    forced = [line for line in fenced_lines_of(ship_text) if FORCED_WORKTREE_REMOVE.search(line)]

    assert forced == [], forced
