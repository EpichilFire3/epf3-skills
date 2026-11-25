"""The leftover report: dirty worktrees marked and apart, locked ones listed, big folders sized.

Expected values come from spec epf3-root, Behaviour 23 ("The sweep's leftover report lists it and
marks it dirty, apart from the clean ones."), Failure 38 ("left in place and listed"), Behaviour 29
("The sweep's leftover report also lists any working folder larger than 1 GB, with its size.
Nothing is deleted on account of size."), and ticket #178 criteria 4, 5 and 13.

Seam: sweep.list_leftovers(start, main_only=True, proc_root=...), the text the session brief shows,
and sweep.sweep for the nothing-deleted case. The report speaks only when a worktree is idle or the
worktrees are large, so each worktree scenario holds one worktree idle since 2001. The 1 GB bound is
checked over a 1 MB folder with BIG_FOLDER_GB patched to 0 (ledger, Ruling 4).
"""

import re

import pytest

SHIP_FOLDER = ".epf3/ship"
DATA_BYTES = 1_000_000


def lines_naming(output, name):
    return [line for line in output.splitlines() if name in line]


@pytest.fixture
def dirty_beside_clean(repo):
    """wt-alpha: unmerged, idle since 2001, an untracked file. wt-bravo: unmerged, clean, made now."""
    repo.worktree("wt-alpha", idle=True, change="untracked")
    repo.worktree("wt-bravo")
    return repo


@pytest.fixture
def ship_folder_data(repo):
    """A 1 MB file in the main checkout's ship working folder."""
    folder = repo.root / SHIP_FOLDER
    folder.mkdir(parents=True)
    data = folder / "data.bin"
    data.write_bytes(b"\x01" * DATA_BYTES)
    return data


def test_leftover_report_marks_the_dirty_worktree_dirty(dirty_beside_clean, run_leftovers):
    output = run_leftovers()

    assert any(re.search(r"\bdirty\b", line, re.IGNORECASE) for line in lines_naming(output, "wt-alpha")), output


def test_leftover_report_lists_the_clean_worktree_without_the_dirty_mark(dirty_beside_clean, run_leftovers):
    output = run_leftovers()

    marked = [line for line in lines_naming(output, "wt-bravo") if re.search(r"dirty", line, re.IGNORECASE)]
    assert ("wt-bravo" in output, marked) == (True, []), output


def test_leftover_report_lists_a_locked_worktree(repo, run_leftovers):
    repo.worktree("wt-locked", merged=True, idle=True, locked=True)

    output = run_leftovers()

    assert "wt-locked" in output, output


def test_leftover_report_lists_a_working_folder_over_the_size_bound_with_its_size(
    ship_folder_data, sweep_module, run_leftovers, monkeypatch
):
    monkeypatch.setattr(sweep_module, "BIG_FOLDER_GB", 0)

    output = run_leftovers()

    assert any(re.search(r"\d", line) for line in lines_naming(output, SHIP_FOLDER)), output


def test_leftover_report_omits_a_one_megabyte_working_folder(ship_folder_data, run_leftovers):
    output = run_leftovers()

    assert SHIP_FOLDER not in output, output


def test_big_folder_bound_is_one_gigabyte(sweep_module):
    assert sweep_module.BIG_FOLDER_GB == 1


@pytest.mark.parametrize("step", ["run_leftovers", "run_sweep"], ids=["leftover_report", "sweep"])
def test_working_folder_over_the_bound_survives(ship_folder_data, sweep_module, monkeypatch, request, step):
    monkeypatch.setattr(sweep_module, "BIG_FOLDER_GB", 0)
    run = request.getfixturevalue(step)

    run()

    assert ship_folder_data.read_bytes() == b"\x01" * DATA_BYTES
