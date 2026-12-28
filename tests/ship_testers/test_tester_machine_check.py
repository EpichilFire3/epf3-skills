"""The testers' machine check reads the laptop's real drive and memory, not WSL's virtual ones.

Expected values come from ticket #224, criteria 1 to 5. The drive's path /mnt/c and the host's free memory
in KB from powershell.exe come from the bundle; the harness sets the floors to 3 GB of disk and 1.5 GB of
memory.

Seams: `check_machine(folder)` of skills/ship/tester.py and, for the shared helper, `check_resources(root)`
of skills/one-shot/preflight.py. The machine is the boundary: free space, mounts, the kernel release and
powershell.exe are fakes. That a reason keeps the testers from starting is test_tester_server.py's.
"""

import os
import platform
import re
import shutil
from pathlib import Path

import pytest

GIB = 2**30
HOST_DRIVE = "/mnt/c"
OTHER_DRIVE = "/mnt/d"

AMPLE_GIB = 811
AT_FLOOR_GIB = 3
SHORT_GIB = 2
SHORTER_GIB = 1

# The figures 2 and 1 as a reason may print them, counted in GiB or in GB, to any precision up to two places;
# a number inside a path is not one.
TWO_GB = r"(?<![\w./-])2(?:\.(?:0|00|1|15))?(?!\.?\d)"
ONE_GB = r"(?<![\w./-])1(?:\.(?:0|00|1|07))?(?!\.?\d)"
DISK = r"\bdisk\b|\bdrive\b"
MEMORY = r"\bmemory\b|\bRAM\b"

WSL_RELEASE = "5.15.167.4-microsoft-standard-WSL2"
LINUX_RELEASE = "6.8.0-50-generic"

NOT_MOUNTED = FileNotFoundError(2, "No such file or directory", HOST_DRIVE)
READ_FAILS = OSError(5, "Input/output error", HOST_DRIVE)


@pytest.fixture
def laptop(machine_check, monkeypatch, tmp_path):
    """Describe the machine. `run_drive_gib` is free on the run folder's drive; `mounts` gives, for a path
    under /mnt, its free GiB or the error that reading it raises. Any other path has ample space."""

    def describe(release, run_drive_gib, mounts, host_memory_gib=16):
        usage = type(shutil.disk_usage("/"))
        real_ismount = os.path.ismount

        def disk_usage(path):
            asked = Path(path)
            found = mounts.get(str(asked), AMPLE_GIB)
            if isinstance(found, OSError):
                raise found
            if asked.is_relative_to(machine_check.drive):
                found = run_drive_gib
            total = 2000 * GIB
            return usage(total, total - found * GIB, found * GIB)

        def ismount(path):
            if str(Path(path)) in mounts:
                return mounts[str(Path(path))] is not NOT_MOUNTED
            return real_ismount(path)

        programs = tmp_path / "windows"
        programs.mkdir()
        powershell = programs / "powershell.exe"
        powershell.write_text(f"#!/bin/sh\necho {host_memory_gib * 2**20}\n", encoding="utf-8")
        powershell.chmod(0o755)
        monkeypatch.setenv("PATH", f"{programs}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setattr(shutil, "disk_usage", disk_usage)
        monkeypatch.setattr(os.path, "ismount", ismount)
        monkeypatch.setattr(platform, "release", lambda: release)
        return machine_check

    return describe


def _names(reason, resource, figure):
    """(the reason names the resource, it gives the figure); (False, False) when testers start."""
    text = reason or ""
    return re.search(resource, text, re.IGNORECASE) is not None, re.search(figure, text) is not None


@pytest.mark.parametrize(
    "virtual_gib",
    [
        pytest.param(AMPLE_GIB, id="virtual-disk-ample"),
        pytest.param(SHORTER_GIB, id="virtual-disk-short"),
    ],
)
def test_wsl_short_windows_drive_stops_testers_with_its_free_space(laptop, virtual_gib):
    machine = laptop(WSL_RELEASE, virtual_gib, {HOST_DRIVE: SHORT_GIB})

    reason = machine.reason_testers_do_not_start()

    assert _names(reason, DISK, TWO_GB) == (True, True), reason


def test_wsl_windows_drive_at_the_floor_lets_testers_start(laptop):
    machine = laptop(WSL_RELEASE, AMPLE_GIB, {HOST_DRIVE: AT_FLOOR_GIB})

    assert machine.reason_testers_do_not_start() is None


def test_linux_short_run_folder_drive_stops_testers_with_its_free_space(laptop):
    machine = laptop(LINUX_RELEASE, SHORT_GIB, {HOST_DRIVE: NOT_MOUNTED})

    reason = machine.reason_testers_do_not_start()

    assert _names(reason, DISK, TWO_GB) == (True, True), reason


def test_linux_short_drive_at_the_windows_path_lets_testers_start(laptop):
    machine = laptop(LINUX_RELEASE, AMPLE_GIB, {HOST_DRIVE: SHORT_GIB})

    assert machine.reason_testers_do_not_start() is None


@pytest.mark.parametrize(
    "failure",
    [pytest.param(NOT_MOUNTED, id="not-mounted"), pytest.param(READ_FAILS, id="read-fails")],
)
def test_unreadable_windows_drive_falls_back_to_the_run_folder_drive(laptop, failure):
    machine = laptop(WSL_RELEASE, SHORT_GIB, {HOST_DRIVE: failure})

    reason = machine.reason_testers_do_not_start()

    assert _names(reason, DISK, TWO_GB) == (True, True), reason


def test_unreadable_windows_drive_with_ample_run_folder_drive_lets_testers_start(laptop):
    machine = laptop(WSL_RELEASE, AMPLE_GIB, {HOST_DRIVE: READ_FAILS})

    assert machine.reason_testers_do_not_start() is None


def test_testers_check_reads_the_drive_preflight_names(laptop):
    machine = laptop(WSL_RELEASE, AMPLE_GIB, {HOST_DRIVE: AMPLE_GIB, OTHER_DRIVE: SHORT_GIB})
    machine.move_host_drive(OTHER_DRIVE)

    reason = machine.reason_testers_do_not_start()

    assert _names(reason, DISK, TWO_GB) == (True, True), reason


def test_environment_check_reads_the_drive_preflight_names(laptop):
    machine = laptop(WSL_RELEASE, AMPLE_GIB, {HOST_DRIVE: AMPLE_GIB, OTHER_DRIVE: SHORT_GIB})
    machine.move_host_drive(OTHER_DRIVE)

    rows = machine.environment_rows()

    short = [row for row in rows if _names(row, DISK, TWO_GB) == (True, True)]
    assert len(short) == 1, rows


def test_wsl_short_host_memory_stops_testers_with_its_free_memory(laptop):
    machine = laptop(WSL_RELEASE, AMPLE_GIB, {HOST_DRIVE: AMPLE_GIB}, host_memory_gib=1)

    reason = machine.reason_testers_do_not_start()

    assert _names(reason, MEMORY, ONE_GB) == (True, True), reason
