"""Each implement stack profile's Verify table carries a wide-run row in place of the full-suite row.

Expected values come from ticket RR-05, What to build ("The implement stack profiles carry a
wide-run row in place of the full-suite row.") and criteria 1 and 4 (the implementer runs one wide
run and no full run), and spec rerun-radius's technical constraint that a full run MUST NOT run for
ticket work, not in the implementer.

Seam: section "Verify" of skills/implement/profiles/python-fastapi.md, typescript-nestjs.md,
typescript-nextjs.md and typescript-react-vite.md, a table with columns Step, Command, If absent. A
row is named by its Step cell.
"""

import re

WIDE = r"\bwide\b"
FULL = r"\bfull\b"


def test_verify_table_has_one_wide_run_row(verify_step_cells):
    wide = [step for step in verify_step_cells if re.search(WIDE, step, re.IGNORECASE)]

    assert len(wide) == 1, f"the profile's Verify table has wide-run rows {wide!r}, not exactly one"


def test_verify_table_has_no_full_run_row(verify_step_cells):
    assert verify_step_cells != [], "the profile has no Verify table rows to read"

    full = [step for step in verify_step_cells if re.search(FULL, step, re.IGNORECASE)]

    assert full == [], f"the profile's Verify table still carries full-suite rows {full!r}"
