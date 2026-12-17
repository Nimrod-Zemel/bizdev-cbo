#!/usr/bin/env python3
"""Mutation testing: change the code in one small way and check that a test notices.

  python3 tools/mutate.py                   every mutant of the default targets
  python3 tools/mutate.py --only calc.py    the files whose path ends this way
  python3 tools/mutate.py --jobs 4          run on four copies at once
  python3 tools/mutate.py --list            print the mutants and run nothing
  python3 tools/mutate.py --json out.json   also write the result as JSON

A mutant no test notices is a hole in the tests, or a change that makes no
difference. Survivors are printed so a person can tell which. A change that
truly makes no difference is recorded in tools/mutants_accepted.json with the
reason, and is then reported as accepted, not as surviving.

The work is done on temporary copies of the repository. Nothing here is changed.
Every file is checked against the tests that are about it, so a full run stays
a matter of minutes. CI runs it once, on one version of Python.
"""

import ast
import concurrent.futures
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("build", os.path.join(ROOT, "tools", "build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

CORE = os.path.join("core", "bizdev_core")
HEADER = build.HEADER
ACCEPTED = os.path.join(ROOT, "tools", "mutants_accepted.json")


def engine_of(skill):
    return os.path.join("bizdev-cbo", "skills", skill, "scripts", build.SKILLS[skill])


ENGINE = engine_of("pricing-pincer")
PINCER = ["test_calc", "test_handoff", "test_data", "test_report"]
# Every target: the file, the tests that run first, and the slower tests that run when the first notice nothing.
TESTS = {
    os.path.join(ENGINE, "calc.py"): (["test_core"] + PINCER, ["test_cli"]),
    os.path.join(ENGINE, "handoff.py"): (["test_core"] + PINCER, ["test_cli"]),
    os.path.join(CORE, "money.py"): (["test_core"] + PINCER, ["test_cli"]),
    os.path.join(CORE, "state.py"): (["test_core", "test_ledger"] + PINCER, ["test_kit", "test_cli"]),
    os.path.join(CORE, "interview.py"): (["test_core"] + PINCER, ["test_kit", "test_cli"]),
    os.path.join(CORE, "text.py"): (["test_core"] + PINCER, ["test_kit", "test_cli"]),
    os.path.join(CORE, "provenance.py"): (["test_core"] + PINCER, ["test_cli"]),
    os.path.join(CORE, "rules.py"): (["test_rules"], ["test_kit"]),
    os.path.join(CORE, "ledger.py"): (["test_ledger"], ["test_kit"]),
    os.path.join(CORE, "kit.py"): (["test_kit"], []),
    os.path.join(CORE, "referrals.py"): (["test_referrals"], ["test_kit"]),
    os.path.join(engine_of("sales-call"), "engine.py"): (["test_call"], []),
    os.path.join(engine_of("proof-of-value"), "engine.py"): (["test_pov"], []),
    os.path.join(engine_of("direct-sales"), "engine.py"): (["test_direct"], []),
    os.path.join(engine_of("icp-friction"), "engine.py"): (["test_icp"], []),
    os.path.join(engine_of("coalition-selling"), "engine.py"): (["test_coalition"], []),
    os.path.join(engine_of("indirect-gtm"), "engine.py"): (["test_indirect"], []),
    os.path.join(engine_of("funnel-pipeline"), "engine.py"): (["test_funnel"], []),
    os.path.join(engine_of("advisory-board"), "engine.py"): (["test_advisory"], []),
    os.path.join(engine_of("bizdev-cbo"), "engine.py"): (["test_cbo"], []),
}
TARGETS = list(TESTS)

COMPARE = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
           ast.NotEq: ast.Eq, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
BINARY = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
BOOLEAN = {ast.And: ast.Or, ast.Or: ast.And}
NAMES = {"ZERO": "ONE", "ONE": "ZERO"}
WORDS = {"stop": "ask", "ask": "note", "note": "ask"}


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _docstrings(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def _owners(tree):
    """For every node, the name of the function it sits in."""
    owner = {}

    def visit(node, name):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            name = node.name
        owner[id(node)] = name
        for child in ast.iter_child_nodes(node):
            visit(child, name)

    visit(tree, "<module>")
    return owner


def _swap(holder, key, value):
    """Put a value in place and return the function that puts the old one back."""
    if isinstance(holder, list):
        old = holder[key]
        holder[key] = value
        return lambda: holder.__setitem__(key, old)
    old = getattr(holder, key)
    setattr(holder, key, value)
    return lambda: setattr(holder, key, old)


def changes(node):
    """The ways one node can be mutated: (what it becomes, a function that does it and returns the undo)."""
    found = []
    if isinstance(node, ast.Compare):
        for index, operator in enumerate(node.ops):
            swap = COMPARE.get(type(operator))
            if swap:
                label = swap.__name__ if len(node.ops) == 1 else "%s (comparison %d)" % (swap.__name__, index + 1)
                found.append((label, lambda i=index, s=swap: _swap(node.ops, i, s())))
    elif isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        swap = BINARY[type(node.op)]
        if not (isinstance(node.op, ast.Add) and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)):
            found.append((swap.__name__, lambda s=swap: _swap(node, "op", s())))
    elif isinstance(node, ast.AugAssign) and type(node.op) in BINARY:
        swap = BINARY[type(node.op)]
        found.append((swap.__name__ + "=", lambda s=swap: _swap(node, "op", s())))
    elif isinstance(node, ast.BoolOp):
        swap = BOOLEAN[type(node.op)]
        found.append((swap.__name__, lambda s=swap: _swap(node, "op", s())))
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        # "not x" becomes "not not x": the test is turned around, whatever x is.
        found.append(("drop not", lambda: _swap(node, "operand", ast.UnaryOp(op=ast.Not(), operand=node.operand))))
    elif isinstance(node, ast.Name) and node.id in NAMES and isinstance(node.ctx, ast.Load):
        found.append((NAMES[node.id], lambda: _swap(node, "id", NAMES[node.id])))
    elif isinstance(node, ast.Constant):
        value = node.value
        if isinstance(value, bool):
            found.append((str(not value), lambda: _swap(node, "value", not value)))
        elif isinstance(value, int):
            found.append((str(value + 1), lambda: _swap(node, "value", value + 1)))
        elif isinstance(value, str) and value in WORDS:
            found.append((repr(WORDS[value]), lambda: _swap(node, "value", WORDS[value])))
    return found


def name_of(path):
    """A short name for a target: its file name, with its folder when two targets share the file name."""
    leaf = os.path.basename(path)
    if sum(1 for other in TARGETS if os.path.basename(other) == leaf) > 1:
        return "%s/%s" % (os.path.basename(os.path.dirname(path)), leaf)
    return leaf


def mutants(path):
    """Every mutant of one file: (key, line, mutated source)."""
    source = read(os.path.join(ROOT, path))
    tree = ast.parse(source)
    skip, owner = _docstrings(tree), _owners(tree)
    result, seen = [], {}
    for node in list(ast.walk(tree)):
        if id(node) in skip:
            continue
        for label, apply in changes(node):
            segment = ast.get_source_segment(source, node) if hasattr(node, "lineno") else None
            segment = " ".join((segment or type(node).__name__).split())[:90]
            key = "%s::%s::%s -> %s" % (name_of(path), owner[id(node)], segment, label)
            seen[key] = seen.get(key, 0) + 1
            if seen[key] > 1:
                key += " #%d" % seen[key]
            undo = apply()
            try:
                mutated = ast.unparse(ast.fix_missing_locations(tree)) + "\n"
            finally:
                undo()
            result.append((key, getattr(node, "lineno", 0), mutated))
    return result


def _place(work, path, source):
    """Write a mutated file into the copy. A core file is also written into every skill."""
    with open(os.path.join(work, path), "w", encoding="utf-8") as handle:
        handle.write(source)
    if path.startswith(CORE):
        for skill in build.SKILLS:
            with open(os.path.join(work, engine_of(skill), "_core", os.path.basename(path)), "w", encoding="utf-8") as handle:
                handle.write(HEADER + source)


def _noticed(work, modules, timeout):
    """True when some test fails on the copy as it stands."""
    command = [sys.executable, "-B", "-m", "unittest", "-q", "-f"] + modules
    try:
        done = subprocess.run(command, cwd=os.path.join(work, "tests"), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return True
    return done.returncode != 0


def _copy():
    work = os.path.join(tempfile.mkdtemp(prefix="mutate-"), "repo")
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".no-bytecode-cache"))
    return work


def _shard(planned, accepted):
    """Run one share of the mutants on a copy of its own: (killed, accepted, survived)."""
    work = _copy()
    killed, equivalent, survived = 0, [], []
    try:
        for path, (key, line, source) in planned:
            fast, slow = TESTS[path]
            original = read(os.path.join(ROOT, path))
            _place(work, path, source)
            try:
                if _noticed(work, fast, 120) or (slow and _noticed(work, slow, 300)):
                    killed += 1
                elif key in accepted:
                    equivalent.append(key)
                else:
                    survived.append("%s:%d  %s" % (path, line, key))
            finally:
                _place(work, path, original)
    finally:
        shutil.rmtree(os.path.dirname(work), True)
    return killed, equivalent, survived


def main(argv):
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    jobs = int(argv[argv.index("--jobs") + 1]) if "--jobs" in argv else min(4, os.cpu_count() or 1)
    targets = [path for path in TARGETS if only is None or path.replace(os.sep, "/").endswith(only)]
    if not targets:
        raise SystemExit("no such target: %s" % only)
    planned = [(path, mutant) for path in targets for mutant in mutants(path)]
    if "--list" in argv:
        for path, (key, line, _) in planned:
            print("%s:%d  %s" % (path, line, key))
        print("%d mutants" % len(planned))
        return 0
    accepted = json.loads(read(ACCEPTED)) if os.path.exists(ACCEPTED) else {}
    started = time.time()
    modules = sorted({module for path in targets for part in TESTS[path] for module in part})
    work = _copy()
    try:
        if _noticed(work, modules, 600):
            raise SystemExit("the tests fail before any mutation: fix that first")
    finally:
        shutil.rmtree(os.path.dirname(work), True)
    shards = [planned[index::jobs] for index in range(jobs)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(lambda shard: _shard(shard, accepted), shards))
    killed = sum(result[0] for result in results)
    equivalent = sorted(key for result in results for key in result[1])
    survived = sorted(line for result in results for line in result[2])
    keys = {mutant[0] for _, mutant in planned}
    stale = sorted(key for key in set(accepted) - keys if only is None)
    total = len(planned)
    print("mutants: %d, killed: %d, accepted as no real change: %d, surviving: %d (%.0f seconds, %d at once)"
          % (total, killed, len(equivalent), len(survived), time.time() - started, jobs))
    for line in survived:
        print("SURVIVED  " + line)
    for key in stale:
        print("STALE     accepted mutant no longer exists: " + key)
    if "--json" in argv:
        with open(argv[argv.index("--json") + 1], "w", encoding="utf-8") as handle:
            json.dump({"mutants": total, "killed": killed, "accepted": equivalent, "survived": survived,
                       "stale": stale, "python": sys.version.split()[0]}, handle, indent=2, ensure_ascii=False)
    return 1 if survived or stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
