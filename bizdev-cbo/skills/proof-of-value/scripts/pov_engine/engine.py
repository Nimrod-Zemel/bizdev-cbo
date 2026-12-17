"""The Proof of Value: which clauses are covered, how it is run, and a brief for the venture's lawyer.

The engine holds the fourteen clauses of the traffic-light guide in three tiers
and checks which were agreed with the customer. It raises flags and asks. It
never words a clause: the brief it prepares gives the lawyer the business
guidelines and the risks to manage, and the lawyer does the drafting.
"""

import os

from . import __version__
from ._core import kit, ledger, referrals, state as st
from ._core.text import finding

HERE = os.path.dirname(os.path.abspath(__file__))
DONE = ("agreed",)
DEAL = ("give", "to_whom", "start", "end", "consideration", "returns", "kpi", "business_step")


def engagement_of(ctx, lead):
    """What was recorded about the Proof of Value with one lead, with the name of its consideration."""
    view = dict(st.get(ctx.data, "pov.engagements.%s" % lead["id"]) or {})
    if view.get("consideration"):
        view["consideration_name"] = kit.both(ledger.item(ctx.tables["considerations"], view["consideration"]))
    return view


def clause_rows(ctx, lead):
    """Every clause with its status for one lead. A clause nobody marked is open."""
    statuses = st.get(ctx.data, "pov.clauses.%s" % lead["id"]) or {}
    return [{"clause": clause, "tier": clause["tier"], "status": statuses.get(clause["id"], "open")}
            for clause in ctx.tables["clauses"]]


def clause_findings(rows):
    """A must clause is asked about one by one. The other two tiers are summed in a note each."""
    found = []
    for row in rows:
        if row["tier"] == "must" and row["status"] == "not_relevant":
            found.append(finding("must_waived", "ask", clause=kit.both(row["clause"])))
        elif row["tier"] == "must" and row["status"] not in DONE:
            found.append(finding("must_open", "ask", clause=kit.both(row["clause"]), why=kit.both(row["clause"], "why")))
    wanted = [kit.both(row["clause"]) for row in rows if row["tier"] == "wanted" and row["status"] in ("open", "discussed")]
    if wanted:
        found.append(finding("wanted_open", "note", clauses=wanted))
    won = [kit.both(row["clause"]) for row in rows if row["tier"] == "jackpot" and row["status"] in DONE]
    if won:
        found.append(finding("jackpot_won", "note", clauses=won))
    return found


def tiers(ctx, rows):
    summary = []
    for tier in ctx.tables["tiers"]:
        mine = [row for row in rows if row["tier"] == tier["id"]]
        summary.append({"id": tier["id"], "name": tier[ctx.lang], "use": tier["use_" + ctx.lang],
                        "agreed": sum(1 for row in mine if row["status"] in DONE), "of": len(mine),
                        "clauses": [{"id": row["clause"]["id"], "name": row["clause"][ctx.lang], "status": row["status"]}
                                    for row in mine]})
    return summary


def management(ctx, engagement):
    """The steps of running a Proof of Value, each marked done when everything it needs was confirmed."""
    return [{"id": row["id"], "phase": ctx.name("manage_phases", row["phase"]), "text": row[ctx.lang],
             "done": all(engagement.get(field) is True for field in row["needs"])}
            for row in ctx.tables["manage"]]


def refer(ctx):
    """What this skill refers onward, over every lead that has a Proof of Value on file."""
    found = []
    for lead in ctx.data.get("leads", []):
        if st.get(ctx.data, "pov.engagements.%s" % lead["id"]):
            found += ctx.check("engagement", engagement_of(ctx, lead), name=lead["name"])
    return referrals.from_findings(ctx.tables["refers"], found)


def check(ctx, args):
    """The flags on one Proof of Value: the clauses by tier, and how it is run."""
    lead = ctx.lead(args.lead)
    rows, engagement = clause_rows(ctx, lead), engagement_of(ctx, lead)
    found = ctx.check("scope", ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today))
    found += clause_findings(rows) + ctx.check("engagement", engagement)
    return {"lead": lead["id"], "name": lead["name"], "tiers": tiers(ctx, rows),
            "manage": management(ctx, engagement), "findings": found}


def _status(ctx, row):
    return ctx.name("clause_statuses", row["status"])


def _value(ctx, engagement, name):
    value = engagement.get(name)
    if name == "consideration" and value:
        return ctx.name("considerations", value)
    return value if value not in (None, "") else ctx.t("doc.unset")


def brief(ctx, args):
    """The brief for the venture's lawyer: business guidelines and risks, and not one word of a clause."""
    lead = ctx.lead(args.lead)
    rows, engagement = clause_rows(ctx, lead), engagement_of(ctx, lead)
    lang, aims = ctx.lang, engagement.get("aims", [])
    blocks = [("h1", ctx.t("doc.brief_title", name=lead["name"])), ("p", ctx.t("doc.disclaimer")),
              ("h2", ctx.t("doc.deal")),
              ("ul", [ctx.t("doc.line_" + name, value=_value(ctx, engagement, name)) for name in DEAL]),
              ("h2", ctx.t("doc.must")),
              ("table", [ctx.t("doc.col_clause"), ctx.t("doc.col_why"), ctx.t("doc.col_status")],
               [[row["clause"][lang], row["clause"]["why_" + lang], _status(ctx, row)]
                for row in rows if row["tier"] == "must"]),
              ("h2", ctx.t("doc.rest"))]
    rest = []
    for row in rows:
        if row["tier"] != "must":
            status = _status(ctx, row)
            if row["clause"]["id"] in aims:
                status = ctx.t("doc.aim", status=status)
            rest.append([row["clause"][lang], ctx.name("tiers", row["tier"]), row["clause"]["why_" + lang], status])
    blocks.append(("table", [ctx.t("doc.col_clause"), ctx.t("doc.col_tier"), ctx.t("doc.col_why"), ctx.t("doc.col_status")], rest))
    blocks += [("h2", ctx.t("doc.risks")),
               ("ul", [ctx.t("doc.risk_line", name=risk[lang], ask=risk["ask_" + lang],
                             note=engagement.get(risk["field"]) or ctx.t("doc.unknown"))
                       for risk in ctx.tables["risks"]]),
               ("h2", ctx.t("doc.flex")),
               ("ul", [ctx.t("doc.flex_yes", value=_value(ctx, engagement, "flex_yes")),
                       ctx.t("doc.flex_no", value=_value(ctx, engagement, "flex_no"))]),
               ("h2", ctx.t("doc.questions")),
               ("p", engagement.get("lawyer_questions") or ctx.t("doc.unknown"))]
    found = clause_findings(rows) + ctx.check("engagement", engagement) + ctx.check("brief", engagement)
    return {"blocks": blocks, "findings": found}


LEAD = (("--lead",), {"required": True})
SKILL = kit.Skill(
    name="proof-of-value", prog="pov", version=__version__, package_dir=HERE, section="pov", settable=("pov.",),
    ledger_commands=("lead", "move", "next", "log"), refer=refer,
    lists={"clauses": "clauses", "tiers": "tiers", "manage": "manage", "risks": "risks"},
    commands=[
        kit.Command("check", check, options=[LEAD]),
        kit.Command("brief", brief, options=[LEAD], document=True),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
