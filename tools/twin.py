#!/usr/bin/env python3
"""The twin check: is a skill that also has a repository of its own still the same skill here?

  python3 tools/twin.py                       check every twin against tools/twins.json
  python3 tools/twin.py --against NAME PATH   compare a twin with the copy in its own repository
  python3 tools/twin.py --lock                record the fingerprints, after a change that was made in both places

A twin lives in two places by the owner's decision of 17 December 2026: in a
repository of its own, for founders who want that one skill, and in this
package, for founders who want all of them. Every change is made in both.

tools/twins.json records, for every twin, its repository and the fingerprint
of its folder. A change to a twin's folder that is made here only fails the
tests, and the message says to make it in both places. The repository of the
twin compares the two folders file by file in a workflow of its own.

The fingerprint is a sha256 over the sorted file paths and their bytes, with
line endings made the same. It is the fingerprint the twin's own repository
computes with its tools/twin.py.
"""

import hashlib
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("build", os.path.join(ROOT, "tools", "build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

LOCK = os.path.join(ROOT, "tools", "twins.json")
SKIP_DIRS = {"__pycache__", ".no-bytecode-cache"}


def folder_of(name):
    return os.path.join(build.PLUGIN, "skills", name)


def files(folder):
    """Every file of a skill folder as {relative path: bytes}."""
    found = {}
    for base, dirs, leaves in os.walk(folder):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS and not name.startswith("."))
        for leaf in sorted(leaves):
            if leaf.endswith((".pyc", ".pyo", ".tmp")) or leaf.startswith("."):
                continue
            path = os.path.join(base, leaf)
            with open(path, "rb") as handle:
                found[os.path.relpath(path, folder).replace(os.sep, "/")] = handle.read().replace(b"\r\n", b"\n")
    return found


def fingerprint(folder):
    digest = hashlib.sha256()
    for rel, content in sorted(files(folder).items()):
        digest.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(content).digest())
    return digest.hexdigest()


def differences(here, there):
    """What sets two copies apart, as sentences. An empty list means they are the same skill."""
    ours, theirs = files(here), files(there)
    found = ["only here: %s" % rel for rel in sorted(set(ours) - set(theirs))]
    found += ["only there: %s" % rel for rel in sorted(set(theirs) - set(ours))]
    found += ["differs: %s" % rel for rel in sorted(set(ours) & set(theirs)) if ours[rel] != theirs[rel]]
    return found


def read_lock():
    with open(LOCK, encoding="utf-8") as handle:
        return json.load(handle)


def problems():
    """What is wrong between the twins and the lock, as sentences."""
    lock, found = read_lock(), []
    if sorted(lock) != sorted(build.TWINS):
        found.append("tools/twins.json does not name exactly the twins of tools/build.py")
    for name in sorted(set(lock) & set(build.TWINS)):
        if fingerprint(folder_of(name)) != lock[name]["fingerprint"]:
            found.append("%s changed here. Make the same change in %s, then run python3 tools/twin.py --lock"
                         % (name, lock[name]["repository"]))
    return found


def main(argv):
    if "--against" in argv:
        name, other = argv[argv.index("--against") + 1], argv[argv.index("--against") + 2]
        found = differences(folder_of(name), other)
        for row in found:
            print("  " + row)
        print("The two copies differ in %d files. Make the change in both places." % len(found) if found
              else "The two copies are the same skill: %s" % fingerprint(folder_of(name)))
        return 1 if found else 0
    if "--lock" in argv:
        lock = read_lock()
        for name in build.TWINS:
            lock[name]["fingerprint"] = fingerprint(folder_of(name))
        with open(LOCK, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        return 0
    found = problems()
    for row in found:
        print(row)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
