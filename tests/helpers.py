"""Shared test helpers: load the engine the way a skill folder is laid out."""

import copy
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
from pincer_engine._core import interview, money, state, text  # noqa: E402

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
