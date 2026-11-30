"""Rules as data: conditions over a record, and the findings they raise.

A skill keeps its checks in a JSON table. Each rule names a finding, its
severity and the conditions under which it is raised. A condition compares a
field of the record with a value, or with another field of the same record
("value_path"). The code only evaluates.
What counts as a problem is written in the table, where the author can read it
and change it without touching code.
"""

from . import state as st
from .money import D, NotANumber
from .text import SEVERITIES, finding

PRESENCE = ("exists", "missing")
EQUALITY = ("eq", "ne", "in", "has")
ORDER = ("lt", "lte", "gt", "gte")
DATES = ("before",)
OPERATORS = PRESENCE + EQUALITY + ORDER + DATES
_EMPTY = (None, "", [], {})


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        return D(value)
    except NotANumber:
        return None


def holds(condition, record, today=None):
    """True when one condition holds for a record. An unknown operator is an error, never a quiet no."""
    operator = condition["op"]
    if operator not in OPERATORS:
        raise ValueError("unknown operator %r" % (operator,))
    value = st.get(record, condition["path"])
    if operator == "exists":
        return value not in _EMPTY
    if operator == "missing":
        return value in _EMPTY
    expected = st.get(record, condition["value_path"]) if "value_path" in condition else condition.get("value")
    if operator == "eq":
        return value == expected
    if operator == "ne":
        return value != expected
    if operator == "in":
        return value in expected
    if operator == "has":
        return isinstance(value, list) and expected in value
    if operator == "before":
        return st.is_date(value) and value < (today or st.today())
    left, right = _number(value), _number(expected)
    if left is None or right is None:
        return False
    if operator == "lt":
        return left < right
    if operator == "lte":
        return left <= right
    if operator == "gt":
        return left > right
    return left >= right


def meets(row, record, today=None):
    """True when the conditions a table row carries under "when" all hold for a record."""
    return all(holds(condition, record, today) for condition in row["when"])


def check(table, record, today=None):
    """The findings a rule table raises for one record, in the table's order."""
    found = []
    for rule in table:
        if all(holds(condition, record, today) for condition in rule.get("when", [])):
            params = {name: st.get(record, path) for name, path in rule.get("params", {}).items()}
            found.append(finding(rule["code"], rule["severity"], **params))
    return found


def _flaw(condition):
    """What is wrong with one condition, or nothing."""
    if condition.get("op") not in OPERATORS or not condition.get("path"):
        return "has a broken condition"
    if condition["op"] not in PRESENCE + DATES and "value" not in condition and "value_path" not in condition:
        return "compares with nothing"
    return None


def row_problems(rows, name):
    """What is wrong with the conditions of table rows that carry "when", as sentences."""
    found = []
    for row in rows:
        for condition in row["when"]:
            if _flaw(condition):
                found.append("row %s in %s %s" % (row["id"], name, _flaw(condition)))
    return found


def problems(table, name):
    """What is wrong with a rule table, as sentences. An empty list means it is sound."""
    found, seen = [], set()
    if not isinstance(table, list):
        return ["rule table %s is not a list" % name]
    for rule in table:
        code = rule.get("code")
        if not code:
            found.append("a rule in %s has no code" % name)
            continue
        if code in seen:
            found.append("rule %s appears twice in %s" % (code, name))
        seen.add(code)
        if rule.get("severity") not in SEVERITIES:
            found.append("rule %s in %s has an unknown severity" % (code, name))
        for condition in rule.get("when", []):
            if _flaw(condition):
                found.append("rule %s in %s %s" % (code, name, _flaw(condition)))
    return found
