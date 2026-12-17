"""The agreement file: one JSON document per pilot agreement.

It holds the name of the partner, one line on the pilot, the founder's
questions for the lawyer, and the rounds. A round is one text (a draft, a
summary of terms, or what the founder told), the answers recorded about it,
and where each clause stands with the customer. Nothing here writes to disk
unless save() is called.
"""

import datetime
import hashlib
import json
import os
import re

SCHEMA = "pilot-agreement-traffic-light/agreement@1"
FACTS = ("partner", "pilot")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class StoreError(ValueError):
    """The file cannot be read as an agreement file."""


def new():
    return {"schema": SCHEMA, "partner": "", "pilot": "", "questions": [], "rounds": []}


def loads(text):
    try:
        data = json.loads(text)
    except ValueError as error:
        raise StoreError("not valid JSON: %s" % error)
    if not isinstance(data, dict):
        raise StoreError("the agreement file must be a JSON object")
    if data.get("schema") != SCHEMA:
        raise StoreError("unknown agreement file schema: %r" % (data.get("schema"),))
    for name in FACTS:
        if not isinstance(data.setdefault(name, ""), str):
            raise StoreError("%r must be text" % name)
    for name in ("questions", "rounds"):
        if not isinstance(data.setdefault(name, []), list):
            raise StoreError("%r must be a list" % name)
    if not all(isinstance(question, str) for question in data["questions"]):
        raise StoreError("every question must be text")
    seen = set()
    for row in data["rounds"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("text"), str):
            raise StoreError("every round must be an object with an id and a text")
        if row["id"] in seen:
            raise StoreError("round %s appears twice" % row["id"])
        seen.add(row["id"])
        for name in ("answers", "positions"):
            if not isinstance(row.setdefault(name, {}), dict):
                raise StoreError("%r of round %s must be an object" % (name, row["id"]))
    return data


def load(path):
    with open(path, encoding="utf-8") as handle:
        return loads(handle.read())


def dumps(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def save(path, data):
    """Write the file whole, through a temporary file, so a crash leaves the old one."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(dumps(data))
    os.replace(temporary, path)


def next_id(data):
    """The next free round id: R and a number above every one in use."""
    highest = 0
    for row in data["rounds"]:
        tail = row["id"][1:]
        if row["id"].startswith("R") and tail.isdigit():
            highest = max(highest, int(tail))
    return "R%d" % (highest + 1)


def add_round(data, text, source, date, label=""):
    row = {"id": next_id(data), "label": label, "source": source, "date": date,
           "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "text": text, "answers": {}, "positions": {}}
    data["rounds"].append(row)
    return row


def round_of(data, ident=None):
    """One round by its id, or the last one. None when there is no such round."""
    if ident is None:
        return data["rounds"][-1] if data["rounds"] else None
    for row in data["rounds"]:
        if row["id"] == ident:
            return row
    return None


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
