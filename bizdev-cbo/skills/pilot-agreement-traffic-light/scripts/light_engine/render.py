"""What a person reads: the card, the negotiation list, the page for the lawyer and the comparison.

Every sentence comes from data/strings.json or from the tables, and every
quote is one the evidence gate let in. The only free text on these pages is
what the founder gave: the partner's name, one line on the pilot, the label of
a round and questions for the lawyer. Nothing here words a contract clause.
"""

from . import verdict
from .tables import UNREAD

ORDER = ("stop", "demand", "try", "aim")
UNREAD_MARK = "?"


def _mark(book, color):
    return book.row("colors", color)["mark"] if color else UNREAD_MARK


def _short(book, check, lang):
    return book.row("checks", check)["short_" + lang]


def _partner(book, data, lang):
    return data.get("partner") or book.t("card.untitled", lang)


def _round_line(book, row, lang, key):
    label = "%s (%s)" % (row["id"], row["label"]) if row.get("label") else row["id"]
    return book.t(key, lang, round=label, source=book.name("sources", row["source"], lang), date=row["date"])


def _evidence(book, line, lang, with_gaps=True):
    """The lines that show what was recorded for one clause."""
    out = []
    for answer, key in (("no", "card.opposite"), ("yes", "card.says")):
        for item in line["checks"][answer]:
            out.append("- " + book.t(key, lang, what=_short(book, item["check"], lang), quote=item["quote"]))
    if with_gaps:
        for answer, key in (("silent", "card.silent"), (UNREAD, "card.unread")):
            names = [_short(book, item["check"], lang) for item in line["checks"][answer]]
            if names:
                out.append("- " + book.t(key, lang, items=", ".join(names)))
    if line["position"] != "open":
        out.append("- " + book.t("card.position", lang, position=book.name("positions", line["position"], lang)))
    return out


def summary(book, lines, lang):
    """The overall color and the sentence beside it: (color or None, sentence)."""
    color = verdict.overall(book, lines)
    if color is None:
        unread = sum(1 for line in lines if line["state"] == UNREAD)
        return None, book.t("overall.incomplete", lang, unread=unread)
    counts = verdict.tally(book, lines)
    return color, book.t("overall." + color, lang, stop=counts["stop"], demand=counts["demand"], tries=counts["try"])


def score_line(book, lines, lang):
    parts = []
    for index, (tier, row) in enumerate(verdict.score(book, lines).items()):
        key = "card.score" if index == 0 else "card.score_more"
        parts.append(book.t(key, lang, tier=book.name("tiers", tier, lang), green=row["green"], total=row["total"]))
    return ", ".join(parts) + "."


def footer(book, row, lang):
    """What every page ends with: it is a recommendation, what was checked, and what was not."""
    out = ["## " + book.t("standing.title", lang), ""]
    out += ["- " + book.t("standing." + name, lang) for name in ("recommendation", "unique", "business")]
    if row is None:
        return out
    out += ["", "## " + book.t("checked.title", lang), ""]
    out += ["- " + book.t("checked." + name, lang) for name in ("quotes", "colors")]
    out += ["", "## " + book.t("unchecked.title", lang), ""]
    names = ["reading", "law", "fit"] + (["talk"] if row["source"] == "talk" else [])
    out += ["- " + book.t("unchecked." + name, lang) for name in names]
    return out


def _by_action(lines):
    """The lines that carry a suggested action other than acceptance, most pressing first."""
    return [(action, [line for line in lines if line["action"] == action]) for action in ORDER]


def card(book, data, row, lang):
    lines = verdict.review(book, row)
    color, sentence = summary(book, lines, lang)
    out = ["# " + book.t("card.title", lang, partner=_partner(book, data, lang)), "",
           _round_line(book, row, lang, "card.round"), ""]
    if color is None:
        out.append("**%s**" % sentence)
    else:
        head = book.t("card.overall", lang, mark=_mark(book, color), color=book.name("colors", color, lang))
        out.append("**%s.** %s" % (head, sentence))
    out += ["", score_line(book, lines, lang), ""]
    out.append("| | %s |" % " | ".join(book.t("card.col_" + name, lang) for name in ("clause", "tier", "state", "action")))
    out.append("| --- | --- | --- | --- | --- |")
    for line in lines:
        action = book.name("action_names", line["action"], lang) if line["action"] else ""
        out.append("| %s | %s | %s | %s | %s |" % (
            _mark(book, line["color"]), book.name("clauses", line["clause"], lang).replace("|", "/"),
            book.name("tiers", line["tier"], lang), book.name("states", line["state"], lang), action))
    out += ["", "## " + book.t("card.details", lang), ""]
    ranked = [line for _action, group in _by_action(lines) for line in group]
    ranked += [line for line in lines if line not in ranked]
    for line in ranked:
        clause = book.row("clauses", line["clause"])
        out.append("### %s %s" % (_mark(book, line["color"]), clause[lang]))
        out.append("")
        if line["state"] != UNREAD:
            out.append(book.t("advice.%s.%s" % (line["tier"], line["state"]), lang))
            out.append("")
        out.append("- " + book.t("card.why", lang, why=clause["why_" + lang]))
        out += _evidence(book, line, lang)
        out.append("")
    return "\n".join(out + footer(book, row, lang)) + "\n"


def blank_round(book):
    """A round in which nothing is written yet: what a founder holds before any text exists."""
    answers = {check["id"]: {"answer": "silent"} for check in book.tables["checks"]}
    return {"id": "", "label": "", "source": "", "date": "", "text": "", "answers": answers, "positions": {}}


def plan(book, data, row, lang):
    """The negotiation list, in the guide's order. With no round it is the list to bring to the first conversation."""
    lines = verdict.review(book, row if row else blank_round(book))
    out = ["# " + book.t("plan.title", lang, partner=_partner(book, data, lang)), ""]
    out.append(_round_line(book, row, lang, "card.round") if row else book.t("plan.prep", lang))
    out += ["", book.t("plan.order", lang), ""]
    for action, group in _by_action(lines):
        if not group and not row:
            continue
        out += ["## " + book.name("action_names", action, lang), ""]
        if not group:
            out += [book.t("plan.none", lang), ""]
        for line in group:
            clause = book.row("clauses", line["clause"])
            out.append("### %s %s" % (_mark(book, line["color"]), clause[lang]))
            out.append("")
            wanted = [_short(book, item["check"], lang) for answer in ("no", "silent", UNREAD) for item in line["checks"][answer]]
            out.append("- " + book.t("plan.ask_for", lang, items=", ".join(wanted)))
            out.append("- " + book.t("plan.argument", lang, why=clause["why_" + lang]))
            if row:
                out += _evidence(book, line, lang, with_gaps=False)
            out.append("")
    have = [book.name("clauses", line["clause"], lang) for line in lines if line["color"] == "green"]
    out += ["## " + book.t("plan.have", lang), ""]
    out += ["- " + name for name in have] if have else [book.t("plan.none", lang)]
    out.append("")
    return "\n".join(out + footer(book, row, lang)) + "\n"


def brief(book, data, row, lang):
    """The business page for the venture's lawyer. It holds no contract wording."""
    lines = verdict.review(book, row)
    out = ["# " + book.t("brief.title", lang, partner=_partner(book, data, lang)), "", book.t("brief.note", lang), "",
           "- " + book.t("brief.pilot", lang, pilot=data.get("pilot") or book.t("brief.unnamed", lang)),
           "- " + _round_line(book, row, lang, "brief.basis"), "", "## " + book.t("brief.attention", lang), ""]
    open_lines = [line for line in lines if line["color"] != "green"]
    ranked = [line for _action, group in _by_action(lines) for line in group]
    ranked += [line for line in open_lines if line not in ranked]
    if not ranked:
        out += [book.t("plan.none", lang), ""]
    for line in ranked:
        clause = book.row("clauses", line["clause"])
        out.append("### %s %s (%s)" % (_mark(book, line["color"]), clause[lang], book.name("tiers", line["tier"], lang)))
        out.append("")
        out.append("- " + book.t("brief.state", lang, state=book.name("states", line["state"], lang)))
        out.append("- " + book.t("brief.wants", lang, why=clause["why_" + lang]))
        out += _evidence(book, line, lang)
        out.append("")
    out += ["## " + book.t("brief.covered", lang), ""]
    covered = [line for line in lines if line["color"] == "green"]
    if not covered:
        out += [book.t("plan.none", lang), ""]
    for line in covered:
        out.append("### %s %s" % (_mark(book, line["color"]), book.name("clauses", line["clause"], lang)))
        out.append("")
        out += _evidence(book, line, lang)
        out.append("")
    out += ["## " + book.t("brief.questions", lang), ""]
    out += ["- " + question for question in data["questions"]] if data["questions"] else [book.t("plan.none", lang)]
    out.append("")
    return "\n".join(out + footer(book, row, lang)) + "\n"


def moves(book, old, new, lang):
    """The comparison of two rounds: one sentence per clause that moved, and the count of each direction."""
    rows = verdict.compare(book, verdict.review(book, old), verdict.review(book, new))
    counts = {name: sum(1 for row in rows if row["direction"] == name) for name in ("better", "worse", "same", "unknown")}
    for row in rows:
        row["text"] = book.t(
            "diff.line", lang, clause=book.name("clauses", row["clause"], lang),
            before="%s %s" % (_mark(book, row["color_before"]), book.name("states", row["before"], lang)),
            after="%s %s" % (_mark(book, row["color_after"]), book.name("states", row["after"], lang)),
            direction=book.t("diff." + row["direction"], lang))
    return {"title": book.t("diff.title", lang, old=old["id"], new=new["id"]), "counts": counts,
            "summary": book.t("diff.summary", lang, **counts), "moves": rows}
