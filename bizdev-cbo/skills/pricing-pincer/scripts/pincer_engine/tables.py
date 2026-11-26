"""Load the skill's data tables. Rules and questions live in JSON, not in code."""

import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")


def _read(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def tables():
    return _read("tables.json")


def bank():
    return _read("interview.json")["questions"]


def strings():
    return _read("i18n.json")["strings"]
