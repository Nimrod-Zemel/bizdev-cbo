"""The sales call: a lead sheet before it, a preparation sheet, and a post-mortem after it.

The engine files what the founder learned and checks that nothing is missing:
the parts of the lead sheet, the four letters of BANT, a next step with a date.
It never scores a lead and never drops one. It shows which signs appeared and
asks, and the founder decides whether to go on.
"""

import os
import sys

from . import __version__
from ._core import kit, ledger, state as st
from ._core.text import finding

HERE = os.path.dirname(os.path.abspath(__file__))
LETTERS = ("need", "authority", "budget", "timeline")
FACTS = ("date", "mode", "language", "theirs", "ours", "goal")


def sheet_parts(ctx, lead):
    """Every part of the lead sheet with what was written in it. A small customer needs the short sheet only."""
    items = st.get(ctx.data, "calls.sheets.%s" % lead["id"]) or []
    full = lead["customer_type"] == "enterprise"
    parts = []
    for part in ctx.tables["sheet_parts"]:
        mine = [item for item in items if item["part"] == part["id"]]
        needed = full or part["short"]
        parts.append({"part": part, "items": mine, "needed": needed, "empty": needed and not mine})
    return parts


def sheet_findings(ctx, lead, parts):
    found = ctx.check("scope", ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today))
    for entry in parts:
        if entry["empty"]:
            found.append(finding("sheet_part_empty", "ask", part=kit.both(entry["part"]),
                                 holds=kit.both(entry["part"], "holds")))
        for item in entry["items"]:
            found += ctx.check("note", item)
    return found


def _item_line(ctx, item):
    basis = ctx.name("bases", item["basis"])
    if item.get("source"):
        return ctx.t("doc.item_sourced", text=item["text"], basis=basis, source=item["source"])
    return ctx.t("doc.item", text=item["text"], basis=basis)


def _sheet_blocks(ctx, parts, heading):
    blocks = []
    for entry in parts:
        if not entry["needed"] and not entry["items"]:
            continue
        row = kit.localized(entry["part"], ctx.lang)
        blocks += [(heading, row["text"]), ("p", row["holds"])]
        if entry["items"]:
            blocks.append(("ul", [_item_line(ctx, item) for item in entry["items"]]))
        else:
            blocks.append(("p", ctx.t("doc.empty")))
    return blocks


def sheet(ctx, args):
    """The lead sheet as a document, with what is still missing in it."""
    lead = ctx.lead(args.lead)
    parts = sheet_parts(ctx, lead)
    blocks = [("h1", ctx.t("doc.sheet_title", name=lead["name"])),
              ("p", ctx.t("doc.depth_" + lead["customer_type"]))]
    return {"blocks": blocks + _sheet_blocks(ctx, parts, "h2"), "findings": sheet_findings(ctx, lead, parts)}


def _fact(ctx, name, value):
    if name == "mode":
        value = ctx.name("modes", value)
    elif isinstance(value, list):
        value = ", ".join(value)
    return ctx.t("doc.fact_" + name, value=value)


def last_debrief(ctx, lead):
    mine = [entry for entry in st.get(ctx.data, "calls.debriefs") or [] if entry["lead"] == lead["id"]]
    return mine[-1] if mine else None


def backup_notes(ctx, lead, debrief):
    """Whom the guide brings in, by what came up in the last call and by the stage of the lead."""
    return ctx.check("backup", dict(debrief or {}, stage=lead["stage"]))


def prep(ctx, args):
    """The preparation sheet: what is known, the structure of the call, the questions and who joins."""
    lead = ctx.lead(args.lead)
    kind, lang = lead["customer_type"], ctx.lang
    setup = st.get(ctx.data, "calls.setups.%s" % lead["id"]) or {}
    parts = sheet_parts(ctx, lead)
    blocks = [("h1", ctx.t("doc.prep_title", name=lead["name"])),
              ("p", ctx.t("doc.customer_type", type=ctx.name("customer_types", kind)))]
    facts = [_fact(ctx, name, setup[name]) for name in FACTS if setup.get(name)]
    if facts:
        blocks += [("h2", ctx.t("doc.meeting")), ("ul", facts)]
    blocks.append(("h2", ctx.t("doc.known")))
    blocks += _sheet_blocks(ctx, parts, "h3")
    blocks += [("h2", ctx.t("doc.structure")),
               ("table", [ctx.t("doc.col_part"), ctx.t("doc.col_time"), ctx.t("doc.col_what")],
                [[row["text"], row["minutes"], row["what"]] for row in ctx.rows("structure")]),
               ("p", ctx.t("doc.swap")),
               ("h2", ctx.t("doc.frame", type=ctx.name("customer_types", kind))),
               ("ul", [ctx.t("doc.frame_line", name=row[lang], letter=row["letter"], question=row["%s_%s" % (kind, lang)])
                       for row in ctx.tables["frame"]]),
               ("h2", ctx.t("doc.bank"))]
    for row in ctx.tables["frame"]:
        blocks += [("h3", row[lang]), ("ul", [question[lang] for question in ctx.tables["questions"][row["id"]]])]
    if kind == "enterprise":
        blocks += [("h2", ctx.t("doc.parties")),
                   ("table", [ctx.t("doc.col_party"), ctx.t("doc.col_objection"), ctx.t("doc.col_response")],
                    [[row["text"], row["objection"], row["response"]] for row in ctx.rows("parties")]),
                   ("p", ctx.t("doc.invite"))]
    blocks += [("h2", ctx.t("doc.backup")),
               ("table", [ctx.t("doc.col_who"), ctx.t("doc.col_when")],
                [[row["text"], row["when"]] for row in ctx.rows("backup")]),
               ("h2", ctx.t("doc.reminders")), ("ul", [row["text"] for row in ctx.rows("reminders")])]
    found = sheet_findings(ctx, lead, parts) + ctx.check("setup", setup) + backup_notes(ctx, lead, last_debrief(ctx, lead))
    return {"blocks": blocks, "findings": found}


def questions(ctx, args):
    """The BANT frame and the question bank for one customer type."""
    kind = ctx.lead(args.lead)["customer_type"] if args.lead else args.type
    if kind not in ledger.ids(ctx.shared["customer_types"]):
        raise st.StateError("give --lead, or --type sme or enterprise")
    lang = ctx.lang
    frame = [{"id": row["id"], "letter": row["letter"], "name": row[lang], "ask": row["%s_%s" % (kind, lang)],
              "bank": [{"id": question["id"], "ask": question[lang]} for question in ctx.tables["questions"][row["id"]]]}
             for row in ctx.tables["frame"]]
    return {"type": kind, "frame": frame, "findings": []}


def _signal_findings(ctx, counts):
    return [finding("signal_seen", "ask", sign=kit.both(row), ask=kit.both(row, "ask"), calls=counts[row["id"]])
            for row in ctx.tables["signals"] if counts.get(row["id"])]


def debrief(ctx, args):
    """File the post-mortem of a call: the four letters, what the customer gave, and the next step."""
    lead = ctx.lead(args.lead)
    record = ctx.form("debrief", args.pairs, text=sys.stdin.read() if args.stdin else None)
    talk = {"lead": lead["id"], "date": record["date"], "with": record["with"]}
    for source, target in (("summary", "said"), ("gave", "signs"), ("minutes", "minutes")):
        if record.get(source) not in (None, "", []):
            talk[target] = record[source]
    talk = ledger.new_conversation(ctx.data, ctx.shared, talk, ctx.today)
    filed = ledger.add(ledger.rows_at(ctx.data, "calls.debriefs"), "D",
                       dict(record, lead=lead["id"], conversation=talk["id"]), ctx.today)
    logged = None
    if record.get("minutes") is not None:
        logged = ledger.new_action(ctx.data, ctx.shared, {"date": record["date"], "kind": "call", "lead": lead["id"],
                                                          "minutes": record["minutes"], "note": talk["id"]}, ctx.today)["id"]
    if ledger.furthest(lead, ctx.shared) < ledger.stage_ids(ctx.shared).index("talked"):
        ledger.move(lead, ctx.shared, "talked", record["date"])
    has_next = bool(record.get("next") and record.get("due"))
    if has_next:
        ledger.set_next(lead, record["next"], record["due"])
    gave = [ledger.item(ctx.shared["currencies"], name) for name in record.get("gave", [])]
    view = dict(filed, has_next=has_next, stage=lead["stage"], gave_names=[kit.both(row) for row in gave])
    found = ctx.check("debrief", view, name=lead["name"])
    found += _signal_findings(ctx, {name: 1 for name in record.get("signals", [])})
    found += backup_notes(ctx, lead, filed)
    return {"debrief": filed, "conversation": talk["id"], "logged": logged,
            "covered": [letter for letter in LETTERS if filed.get(letter)],
            "confidence": filed.get("confidence"), "gave": [row[ctx.lang] for row in gave],
            "lead": ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today), "findings": found}


def signals(ctx, args):
    """The signs to weigh, and for one lead: which of them appeared, in how many calls. No score."""
    if not args.lead:
        return {"signals": ctx.rows("signals"), "findings": []}
    lead = ctx.lead(args.lead)
    mine = [entry for entry in st.get(ctx.data, "calls.debriefs") or [] if entry["lead"] == lead["id"]]
    counts, last = {}, {}
    for entry in mine:
        for name in entry.get("signals", []):
            counts[name] = counts.get(name, 0) + 1
            last[name] = max(last.get(name, ""), entry["date"])
    seen = [dict(kit.localized(row, ctx.lang), calls=counts[row["id"]], last=last[row["id"]])
            for row in ctx.tables["signals"] if row["id"] in counts]
    return {"lead": lead["id"], "name": lead["name"], "calls": len(mine), "seen": seen,
            "stopped": lead.get("stopped"), "findings": _signal_findings(ctx, counts)}


PAIRS = (("pairs",), {"nargs": "*", "metavar": "field=value"})
LEAD = (("--lead",), {"required": True})
SKILL = kit.Skill(
    name="sales-call", prog="call", version=__version__, package_dir=HERE, section="calls", settable=("calls.",),
    ledger_commands=("lead", "move", "next", "stop", "log"),
    lists={"structure": "structure", "postmortem": "postmortem", "backup": "backup", "parties": "parties"},
    commands=[
        kit.Command("sheet", sheet, options=[LEAD], document=True),
        kit.Command("prep", prep, options=[LEAD], document=True),
        kit.Command("questions", questions, options=[(("--lead",), {}), (("--type",), {})]),
        kit.Command("debrief", debrief, write=True,
                    options=[LEAD, (("--stdin",), {"action": "store_true", "help": "read the summary from standard input"}),
                             PAIRS]),
        kit.Command("signals", signals, options=[(("--lead",), {})]),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
