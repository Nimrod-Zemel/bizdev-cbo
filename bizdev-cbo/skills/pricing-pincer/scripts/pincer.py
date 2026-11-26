#!/usr/bin/env python3
"""Entry point of the pricing-pincer engine.

Standard library only: no network, no subprocess, no environment reads.
A file is written only when a command is given --write or --out.
"""

import os
import sys

sys.dont_write_bytecode = True


def _load_engine():
    here = os.path.dirname(os.path.abspath(__file__))
    # A file planted beside this script must never shadow the standard library,
    # and a planted .pyc must never run in place of the source.
    sys.path[:] = [entry for entry in sys.path if os.path.abspath(entry or os.getcwd()) != here]
    sys.pycache_prefix = os.path.join(here, ".no-bytecode-cache")
    import importlib.util

    package = os.path.join(here, "pincer_engine")
    spec = importlib.util.spec_from_file_location(
        "pincer_engine", os.path.join(package, "__init__.py"), submodule_search_locations=[package])
    module = importlib.util.module_from_spec(spec)
    sys.modules["pincer_engine"] = module
    spec.loader.exec_module(module)
    from pincer_engine import cli

    return cli


if __name__ == "__main__":
    sys.exit(_load_engine().main(sys.argv[1:]))
