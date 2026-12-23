#!/usr/bin/env python3
"""Pack this folder's package.json + extension.js into a .vsix (no Node or vsce needed). Prints the path."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "skills", "setup-skills", "shared"))
import vscode_ext  # noqa: E402  the shared folder joins the path on the line above


def build(out_dir: str) -> str:
    return vscode_ext.build_vsix(HERE, out_dir)


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else HERE))
