"""Shared test helpers: load the engines the way a skill folder is laid out."""

import contextlib
import copy
import importlib
import io
import json
import os
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "bizdev-cbo", "skills", "pricing-pincer")
SCRIPTS = os.path.join(SKILL, "scripts")
SCRIPT = os.path.join(SCRIPTS, "pincer.py")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from pincer_engine import calc, handoff, report, tables as tb  # noqa: E402
from pincer_engine._core import interview, kit, ledger, money, rules, state, text  # noqa: E402

TABLES = tb.tables()
BANK = tb.bank()
STRINGS = text.Strings(tb.strings())


def fixture(name):
    return state.load(os.path.join(FIXTURES, name + ".json"))


def clone(data):
    return copy.deepcopy(data)


def codes(findings, severity=None):
    return [item["code"] for item in findings if severity in (None, item["severity"])]


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle, parse_float=Decimal)


def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


SHARED = read_json(os.path.join(ROOT, "core", "shared.json"))


def skill_folder(skill):
    return os.path.join(ROOT, "bizdev-cbo", "skills", skill)


def engine_of(skill, package):
    """The engine module of a skill that runs on the shared command line."""
    scripts = os.path.join(skill_folder(skill), "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return importlib.import_module(package + ".engine")


def call(main, argv, stdin=None):
    """Run a command line in this process: (exit code, standard output, standard error)."""
    out, err, keep = io.StringIO(), io.StringIO(), sys.stdin
    sys.stdin = io.StringIO(stdin or "")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
    finally:
        sys.stdin = keep
    return code, out.getvalue(), err.getvalue()


def call_json(main, argv, stdin=None):
    """Run a command that prints JSON: (exit code, the parsed output)."""
    code, out, err = call(main, argv, stdin)
    return code, (json.loads(out, parse_float=Decimal) if out.strip() else {"error": err.strip()})
