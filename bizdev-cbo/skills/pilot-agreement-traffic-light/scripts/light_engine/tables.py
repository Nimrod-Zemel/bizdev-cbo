"""The book: everything the engine knows, read from data/ as JSON.

The clauses, the checks, the table that turns a state into a color and every
sentence a person reads live in two JSON files. The code only looks things up.
problems() is the self-check: it says what is wrong with the tables, so a
change to them cannot quietly break the engine or its tone.
"""

import json
import os
import string

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
LANGS = ("he", "en")
UNREAD = "unread"
DASHES = tuple(chr(code) for code in (0x2013, 0x2014, 0x2015))
TONED = ("advice.", "overall.", "standing.")


class Book:
    def __init__(self, tables, strings):
        self.tables = tables
        self.strings = strings
        self.limits = tables["limits"]

    def ids(self, table):
        return [row["id"] for row in self.tables[table]]

    def row(self, table, ident):
        for row in self.tables[table]:
            if row["id"] == ident:
                return row
        raise KeyError("no %r in %s" % (ident, table))

    def name(self, table, ident, lang):
        return self.row(table, ident)[lang]

    def checks_of(self, clause):
        return [check for check in self.tables["checks"] if check["clause"] == clause]

    def allowed(self, check):
        """The answers one check can take."""
        return self.tables["kinds"][check["kind"]]

    def t(self, key, lang, **params):
        return self.strings[key][lang].format(**params)


def read(folder=DATA):
    with open(os.path.join(folder, "tables.json"), encoding="utf-8") as handle:
        tables = json.load(handle)
    with open(os.path.join(folder, "strings.json"), encoding="utf-8") as handle:
        strings = json.load(handle)["strings"]
    return Book(tables, strings)


def blanks(template):
    """The names of the blanks a sentence leaves open."""
    return sorted({name for _text, name, _spec, _conv in string.Formatter().parse(template) if name})


def _texts(book):
    """Every sentence in the book, as (where, language, text)."""
    for key, entry in sorted(book.strings.items()):
        for lang in LANGS:
            yield key, lang, entry.get(lang, "")
    for table in ("tiers", "clauses", "checks", "answers", "sources", "positions", "states", "colors", "action_names"):
        for row in book.tables[table]:
            for field, value in sorted(row.items()):
                if field.endswith(("he", "en")) and isinstance(value, str):
                    yield "%s.%s.%s" % (table, row["id"], field), field[-2:], value


def _tone(book):
    """Advice is a recommendation: no order in it, a suggestion in every line, and the call left with the founder on a red."""
    found = []
    tone = book.tables["tone"]
    reds = {"advice.%s.%s" % (tier, state) for tier, row in book.tables["verdict"].items()
            for state, color in row.items() if color == "red"} | {"overall.red"}
    for key, entry in sorted(book.strings.items()):
        if not key.startswith(TONED):
            continue
        for lang in LANGS:
            text = entry.get(lang, "").casefold()
            for word in tone["forbidden"][lang]:
                if word.casefold() in text:
                    found.append("%s (%s) gives an order: %s" % (key, lang, word))
            if key.startswith("standing."):
                continue
            if key != "overall.incomplete" and not any(word.casefold() in text for word in tone["suggests"][lang]):
                found.append("%s (%s) does not read as a suggestion" % (key, lang))
            if key in reds and not any(word.casefold() in text for word in tone["yours"][lang]):
                found.append("%s (%s) does not leave the call with the founder" % (key, lang))
    return found


def problems(book):
    """What is wrong with the tables, as sentences. An empty list means they are sound."""
    found = []
    tables = book.tables
    tiers, states, colors = book.ids("tiers"), book.ids("states"), book.ids("colors")
    answers, actions = book.ids("answers"), book.ids("action_names")
    for table in ("tiers", "clauses", "checks", "answers", "sources", "positions", "states", "colors", "action_names"):
        ids = book.ids(table)
        if len(ids) != len(set(ids)):
            found.append("an id appears twice in %s" % table)
    clauses = book.ids("clauses")
    for clause in tables["clauses"]:
        if clause["tier"] not in tiers:
            found.append("clause %s has an unknown tier" % clause["id"])
        if not book.checks_of(clause["id"]):
            found.append("clause %s has no check" % clause["id"])
    for check in tables["checks"]:
        if check["clause"] not in clauses:
            found.append("check %s belongs to no clause" % check["id"])
        if not check["id"].startswith(check["clause"] + "."):
            found.append("check %s is not named after its clause" % check["id"])
        if check["kind"] not in tables["kinds"]:
            found.append("check %s has an unknown kind" % check["id"])
    for kind, allowed in sorted(tables["kinds"].items()):
        if not allowed or any(answer not in answers for answer in allowed):
            found.append("kind %s allows an unknown answer" % kind)
    judged = sorted(state for state in states if state != UNREAD)
    if UNREAD not in states:
        found.append("the states do not name the unread one")
    for name in ("verdict", "actions"):
        if sorted(tables[name]) != sorted(tiers):
            found.append("%s does not cover exactly the tiers" % name)
    for tier in tiers:
        row = tables["verdict"].get(tier, {})
        if sorted(row) != judged:
            found.append("verdict of %s does not cover exactly the states" % tier)
        for color in sorted(set(row.values())):
            if color not in colors:
                found.append("verdict of %s names an unknown color" % tier)
            elif tables["actions"].get(tier, {}).get(color) not in actions:
                found.append("no action for a %s clause that is %s" % (tier, color))
        for state in row:
            if "advice.%s.%s" % (tier, state) not in book.strings:
                found.append("no advice for a %s clause that is %s" % (tier, state))
    for color in tables["overall"]:
        if color not in colors or "overall." + color not in book.strings:
            found.append("the overall order names a color with no text: %s" % color)
    limits = [tables["limits"].get(name) for name in ("quote_min", "quote_max", "text_max")]
    if not all(isinstance(value, int) and not isinstance(value, bool) for value in limits) or not 0 < limits[0] < limits[1] < limits[2]:
        found.append("the limits are not three rising whole numbers")
    for key, entry in sorted(book.strings.items()):
        if sorted(entry) != sorted(LANGS):
            found.append("string %s is not in exactly the two languages" % key)
        elif blanks(entry["he"]) != blanks(entry["en"]):
            found.append("string %s leaves different blanks in the two languages" % key)
    for where, lang, text in _texts(book):
        if not text.strip():
            found.append("%s is empty in %s" % (where, lang))
        if any(dash in text for dash in DASHES):
            found.append("%s holds a long dash" % where)
    return found + _tone(book)
