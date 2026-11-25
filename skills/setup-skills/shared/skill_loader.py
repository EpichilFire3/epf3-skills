"""Load a sibling skill's script as a module at run time, from the checkout it sits in.

Shared by the setup-time scripts (migrate.py, tools.py). Hooks keep their own loaders, since a
hook may not import setup-time code.
"""

import importlib.util
import os
import sys


def load_hook(here, *parts):
    """The script at `<here>/../<parts>` as a module, with bytecode writing off."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("epf3_" + parts[-1][:-3].replace("-", "_"),
                                                  os.path.join(here, "..", *parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
