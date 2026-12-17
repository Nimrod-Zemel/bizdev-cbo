"""The venture file: one JSON document every bizdev-cbo skill reads and writes.

One definition per number. A skill runs without a file too; with one, it skips
what is already known. Every skill keeps its own section, and all of them share
three lists: leads, conversations and actions. A skill also leaves there what it
refers on to another skill. Nothing here writes to disk unless save() is called.
"""

import datetime
import json
import os
import re
from decimal import Decimal

from . import referrals

SCHEMA = "bizdev-cbo/venture@1"
LISTS = ("leads", "conversations", "actions")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class StateError(ValueError):
    """The venture file cannot be read as a venture file."""


def new_state():
    return {"schema": SCHEMA, "venture": {}, "pricing": {}}


def loads(text):
    try:
        data = json.loads(text, parse_float=Decimal)
    except ValueError as error:
        raise StateError("not valid JSON: %s" % error)
    if not isinstance(data, dict):
        raise StateError("the venture file must be a JSON object")
    if data.get("schema") != SCHEMA:
        raise StateError("unknown venture file schema: %r" % (data.get("schema"),))
    for section in ("venture", "pricing"):
        if not isinstance(data.setdefault(section, {}), dict):
            raise StateError("%r must be an object" % section)
    for name in LISTS:
        if name in data and not isinstance(data[name], list):
            raise StateError("%r must be a list" % name)
    flaw = referrals.flaw(data.get(referrals.KEY))
    if flaw:
        raise StateError(flaw)
    return data


def load(path):
    with open(path, encoding="utf-8") as handle:
        return loads(handle.read())


def _default(value):
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    raise TypeError("cannot serialise %r" % type(value).__name__)


def dumps(data):
    return json.dumps(data, ensure_ascii=False, indent=2, default=_default) + "\n"


def save(path, data):
    """Write the file whole, through a temporary file, so a crash leaves the old one."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(dumps(data))
    os.replace(temporary, path)


def get(data, dotted, default=None):
    node = data
    for key in dotted.split("."):
        if not isinstance(node, dict) or key not in node:
            return default
        node = node[key]
    return node


def put(data, dotted, value):
    keys = dotted.split(".")
    node = data
    for key in keys[:-1]:
        child = node.get(key)
        if child is None:
            child = {}
            node[key] = child
        elif not isinstance(child, dict):
            raise StateError("cannot set %r: %r already holds a value" % (dotted, key))
        node = child
    node[keys[-1]] = value
    return data


def section(data, name):
    """A skill's own part of the venture file, created when it is first needed."""
    node = data.setdefault(name, {})
    if not isinstance(node, dict):
        raise StateError("%r must be an object" % name)
    return node


def records(data, name):
    """One of the shared lists (leads, conversations, actions), created when first needed."""
    if name not in LISTS:
        raise StateError("%r is not a shared list" % name)
    rows = data.setdefault(name, [])
    if not isinstance(rows, list):
        raise StateError("%r must be a list" % name)
    return rows


def next_id(rows, prefix):
    """The next free id in a list of records: the prefix and a number above every one in use."""
    highest = 0
    for row in rows:
        tail = str(row.get("id", ""))[len(prefix):]
        if str(row.get("id", "")).startswith(prefix) and tail.isdigit():
            highest = max(highest, int(tail))
    return "%s%d" % (prefix, highest + 1)


def today():
    return datetime.date.today().isoformat()


def days_between(earlier, later):
    """Whole days from one YYYY-MM-DD date to another. None when either is not a date."""
    if not is_date(earlier) or not is_date(later):
        return None
    return (datetime.date.fromisoformat(later) - datetime.date.fromisoformat(earlier)).days


def shift(date, days):
    """The date a number of days after a YYYY-MM-DD date."""
    return (datetime.date.fromisoformat(date) + datetime.timedelta(days=days)).isoformat()


def is_date(text):
    """True for a real calendar date written YYYY-MM-DD, and for nothing else."""
    if not isinstance(text, str) or not _DATE.match(text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True
