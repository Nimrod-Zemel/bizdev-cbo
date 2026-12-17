#!/usr/bin/env python3
"""Entry point of the pilot-agreement-traffic-light engine.

Standard library only: no network, no subprocess, no environment reads.
A file is written only when a command is given --write or --out.
"""

import os
import sys

sys.dont_write_bytecode = True


def _same_folder(one, other):
    """True when two paths are the same folder, through links and on a file system that ignores case."""
    try:
        return os.path.samefile(one, other)
    except OSError:
        return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


def _load_engine():
    here = os.path.dirname(os.path.abspath(__file__))
    # A file planted beside this script must never shadow the standard library,
    # and a planted .pyc must never run in place of the source. Python records
    # this folder with its links resolved, so the comparison resolves them too.
    sys.path[:] = [entry for entry in sys.path if not _same_folder(entry or os.getcwd(), here)]
    sys.pycache_prefix = os.path.join(here, ".no-bytecode-cache")
    import importlib.util

    package = os.path.join(here, "light_engine")
    spec = importlib.util.spec_from_file_location(
        "light_engine", os.path.join(package, "__init__.py"), submodule_search_locations=[package])
    module = importlib.util.module_from_spec(spec)
    sys.modules["light_engine"] = module
    spec.loader.exec_module(module)
    from light_engine import cli

    return cli


if __name__ == "__main__":
    sys.exit(_load_engine().main(sys.argv[1:]))
