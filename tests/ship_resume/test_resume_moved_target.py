"""A resume where nothing changed but the target moved follows the moved-target rules.

Expected values come from ticket RR-10 criterion 2: "Given a resume where nothing changed but the
target moved, then the checks follow the moved-target rules as today." The moved-target rules live in
skills/ship/moved-target.md ("When the target moved"); the reuse of passed checks (Behaviour 27) is an
exception the resume text routes there, so a moved target does not take the reuse path.

Seam: skills/ship/resume.md, the "Reuse on resume." block, or any unit of the file that names the
reuse together with the moved target and moved-target.md.
"""

MOVED_TARGET = r"\btarget\b[^.;]{0,20}\bmoved\b|\bmoved\b[^.;]{0,5}\btarget\b|\bmoved-target\b"
MOVED_TARGET_RULES = r"\bmoved-target(\.md)?\b"
REUSE = r"\breus\w*"


def test_resume_on_a_moved_target_follows_the_moved_target_rules(reuse_units, resume_units, unit_matches):
    in_reuse_block = unit_matches(reuse_units, MOVED_TARGET, MOVED_TARGET_RULES)
    beside_the_reuse = unit_matches(resume_units, MOVED_TARGET, MOVED_TARGET_RULES, REUSE)

    assert in_reuse_block or beside_the_reuse, (
        "resume.md does not route a resume on a moved target to the moved-target rules instead of the reuse"
    )
