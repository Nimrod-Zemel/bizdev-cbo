"""The venture file: one JSON document every bizdev-cbo skill reads and writes.

One definition per number. A skill runs without a file too; with one, it skips
what is already known. Nothing here writes to disk unless save() is called.
"""

import datetime
import json
import os
import re
from decimal import Decimal

SCHEMA = "bizdev-cbo/venture@1"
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


def today():
    return datetime.date.today().isoformat()


def is_date(text):
    """True for a real calendar date written YYYY-MM-DD, and for nothing else."""
    if not isinstance(text, str) or not _DATE.match(text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True
