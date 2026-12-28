"""one-shot's environment check reports the real drive behind the machine's virtual disk.

Expected values come from ticket UA-06 criterion 3 ("when it reports disk, then it includes the real drive
behind the machine's virtual disk") and spec upstream-adoption, Behaviour 27 rule 10. The levels ok, WARN
and FAIL, the disk bounds (warn under 10 GB, fail under 3 GB) and the drive's path /mnt/c come from the
bundle.

Seam: `check_resources(root)` of skills/one-shot/preflight.py and the rows it collects. The machine is the
boundary: free space, mounts and the kernel release are fakes, memory is read as it is and its row ignored.
"""

import os
import platform
import re
import shutil

import pytest

GIB = 2**30
HOST_DRIVE = "/mnt/c"

VIRTUAL_FREE_GIB = 811
HOST_FREE_GIB = 437

# The same free space counted in GiB or in GB.
VIRTUAL_FREE = r"(?<!\d)(?:811|870|871)(?!\d)"
HOST_FREE = r"(?<!\d)(?:437|469)(?!\d)"

WSL_RELEASE = "5.15.167.4-microsoft-standard-WSL2"
LINUX_RELEASE = "6.8.0-50-generic"


@pytest.fixture
def disk_rows(preflight, monkeypatch, tmp_path):
    """The disk rows of the check, each as text. `host_free_gib` is the Windows drive's free space, or
    None on a machine that has no such drive."""

    def read(host_free_gib):
        usage = type(shutil.disk_usage("/"))
        real_ismount = os.path.ismount
        has_host = host_free_gib is not None

        def is_host(path):
            return str(path).rstrip("/") == HOST_DRIVE

        def disk_usage(path):
            if is_host(path) and not has_host:
                raise FileNotFoundError(2, "No such file or directory", HOST_DRIVE)
            free = (host_free_gib if is_host(path) else VIRTUAL_FREE_GIB) * GIB
            total = 2000 * GIB
            return usage(total, total - free, free)

        monkeypatch.setattr(shutil, "disk_usage", disk_usage)
        monkeypatch.setattr(os.path, "ismount", lambda path: has_host if is_host(path) else real_ismount(path))
        monkeypatch.setattr(platform, "release", lambda: WSL_RELEASE if has_host else LINUX_RELEASE)
        preflight.check_resources(str(tmp_path))
        rows = [str(row) for row in preflight.rows]
        return [row for row in rows if re.search(r"\bdisk\b|\bdrive\b", row, re.IGNORECASE)]

    return read


def _rows_with(rows, pattern):
    return [row for row in rows if re.search(pattern, row)]


def test_environment_check_reports_the_drive_behind_the_virtual_disk(disk_rows):
    rows = disk_rows(HOST_FREE_GIB)

    assert _rows_with(rows, HOST_FREE) != [], f"no row gives the Windows drive's free space: {rows}"


def test_environment_check_still_reports_the_virtual_disk(disk_rows):
    rows = disk_rows(HOST_FREE_GIB)

    assert _rows_with(rows, VIRTUAL_FREE) != [], f"no row gives the virtual disk's free space: {rows}"


@pytest.mark.parametrize(
    "host_free_gib, flagged",
    [pytest.param(1, True, id="short"), pytest.param(HOST_FREE_GIB, False, id="ample")],
)
def test_host_drive_is_flagged_only_when_short(disk_rows, host_free_gib, flagged):
    rows = disk_rows(host_free_gib)

    assert (rows != [], _rows_with(rows, r"\b(?:WARN|FAIL)\b") != []) == (True, flagged), rows


def test_machine_without_a_virtual_disk_reports_only_its_own(disk_rows):
    rows = disk_rows(None)

    reported = (_rows_with(rows, VIRTUAL_FREE) != [], _rows_with(rows, HOST_DRIVE) != [])
    assert reported == (True, False), rows
