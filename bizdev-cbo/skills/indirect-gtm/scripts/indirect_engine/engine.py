"""Indirect go-to-market: when to sell through a partner, which kind, on what terms, and how the channel is kept alive.

The engine holds the readiness gate, the scorecard of a partner, the test of
whether the partner will bury the product, the twenty clauses of the agreement
in three tiers, and the numbers of a running channel. It raises flags and
asks. Which partner to choose stays with the founder, and the venture's lawyer
drafts the agreement.
"""

import os

from . import __version__
from ._core import kit, ledger, rules, state as st
from ._core.money import D, ZERO

HERE = os.path.dirname(os.path.abspath(__file__))
NUMBERS = ("meetings", "registered", "certified", "won", "lost", "user_calls")
DEAL = ("type", "territory", "exclusivity", "accounts")
OPEN = ("open", "discussed")


def own(ctx, part, default):
    """One part of the skill's section of the venture file, or a default when nothing was recorded."""
    return st.get(ctx.data, "indirect." + part) or default


def partner_of(ctx, partner_id):
    return ledger.find(own(ctx, "partners", []), partner_id)


def defense(ctx, topic):
    """The guide's note for defense and government ventures on one topic, when the venture said it is one."""
    note = kit.both(ledger.item(ctx.tables["defense"], topic))
    return ctx.check("defense", {"defense": own(ctx, "case", {}).get("defense"), "note": note})


def gate(ctx, args):
    """The readiness gate before approaching a partner: all six items, not most of them."""
    ready, marks, lang = own(ctx, "readiness", {}), own(ctx, "kit", {}), ctx.lang
    assets = [{"id": asset["id"], "name": asset[lang], "status": marks.get(asset["id"], "missing")} for asset in ctx.tables["assets"]]
    lacking = [kit.both(asset) for asset in ctx.tables["assets"] if marks.get(asset["id"], "missing") == "missing"]
    view = dict(ready, kit_ready=not lacking)
    held = {row["id"]: rules.meets(row, view, ctx.today) for row in ctx.tables["gate"]}
    closed = [kit.line(row) for row in ctx.tables["gate"] if not held[row["id"]]]
    found = ctx.check("gate", {"closed": closed, "assets": lacking, "direct_team": ready.get("direct_team")})
    return {"open": not closed,
            "items": [{"id": row["id"], "text": row[lang], "holds": held[row["id"]]} for row in ctx.tables["gate"]],
            "kit": assets, "kit_rules": ctx.rows("kit_rules"), "kit_test": ctx.rows("kit_test")[0]["text"],
            "timing": ctx.rows("timing"), "findings": found + defense(ctx, "gate") + defense(ctx, "kit")}


def refer(ctx):
    """What this skill refers onward: every gate item that does not hold, once the founder has started on the gate."""
    if not own(ctx, "readiness", {}):
        return []
    return [{"code": "gate_closed", "detail": item["id"]} for item in gate(ctx, None)["items"] if not item["holds"]]


def fit(ctx, args):
    """Why indirect, what speaks against it, and which kinds of partner the three questions leave."""
    case, lang = own(ctx, "case", {}), ctx.lang
    view = dict(case, own_deals=own(ctx, "readiness", {}).get("own_deals"))
    reasons = [row for row in ctx.tables["fits"] if rules.meets(row, view, ctx.today)]
    against = [row for row in ctx.tables["misfits"] if rules.meets(row, view, ctx.today)]
    deciders = ctx.tables["deciders"]
    kinds = [kind for kind in ctx.tables["types"]
             if all(case.get(row["id"], kind[row["id"]]) == kind[row["id"]] for row in deciders)]
    found = ctx.check("fit", {"reasons": reasons, "against": [kit.line(row) for row in against],
                              "named_accounts": case.get("named_accounts"),
                              "open": [kit.both(row) for row in deciders if row["id"] not in case],
                              "candidates": [kit.both(kind) for kind in kinds]})
    return {"reasons": [row[lang] for row in reasons], "against": [row[lang] for row in against],
            "named_accounts": case.get("named_accounts", []),
            "questions": [{"id": row["id"], "ask": row[lang], "answer": case.get(row["id"])} for row in deciders],
            "candidates": [kit.localized(kind, lang) for kind in kinds],
            "findings": found + defense(ctx, "fit") + defense(ctx, "types")}


def partner_view(ctx, partner):
    """A partner with the facts the rules ask about."""
    kind = ledger.item(ctx.tables["types"], partner["type"]) if partner.get("type") else {}
    return dict(partner,
                broker=kind.get("broker") is True,
                unchecked=[kit.both(row) for row in ctx.tables["scorecard"] if row["id"] not in partner],
                untested=[kit.both(row) for row in ctx.tables["cannibal"] if row["field"] not in partner],
                references=partner.get("ref_active") is True and partner.get("ref_left") is True,
                gaps=[kit.both(row) for row in ctx.tables["compliance"] if partner.get(row["field"]) is not True],
                named_accounts=own(ctx, "case", {}).get("named_accounts"))


def qualify(ctx, args):
    """The flags on one partner: the scorecard, the catalog test, the references, and what an agent has to show."""
    partner = partner_of(ctx, args.partner)
    view, lang, found = partner_view(ctx, partner), ctx.lang, []
    for row in ctx.tables["scorecard"]:
        mark = {"mark": partner.get(row["id"]), "name": kit.both(row), "flag": kit.both(row, "flag")}
        found += ctx.check("criterion", mark, partner=partner["name"])
    scorecard = [dict(kit.localized(row, lang), mark=partner.get(row["id"])) for row in ctx.tables["scorecard"]]
    return {"partner": partner["id"], "name": partner["name"], "scorecard": scorecard,
            "red": sum(1 for row in scorecard if row["mark"] == "red"),
            "catalog_test": [dict(kit.localized(row, lang), answer=partner.get(row["field"])) for row in ctx.tables["cannibal"]],
            "claims": ctx.rows("claims") if view["broker"] else [], "decision": partner.get("decision"),
            "findings": found + ctx.check("partner", view) + defense(ctx, "qualify")}


def cover(ctx, args):
    """Mark the status of clauses in the agreement with one partner, clause=status."""
    partner = partner_of(ctx, args.partner)
    path = "indirect.clauses.%s" % partner["id"]
    if args.pairs:
        marks = ledger.clean_map(ctx.tables["forms"]["cover"], ledger.parse(args.pairs), ctx.vocab)
        ledger.node_at(ctx.data, path).update(marks)
    return {"record": st.get(ctx.data, path) or {}}


def clause_rows(ctx, partner):
    """Every clause with its status for one partner. A clause nobody marked is open."""
    marks = own(ctx, "clauses.%s" % partner["id"], {})
    return [{"id": clause["id"], "tier": clause["tier"], "status": marks.get(clause["id"], "open"),
             "clause": kit.both(clause), "why": kit.both(clause, "why")} for clause in ctx.tables["clauses"]]


def clause_findings(ctx, rows, name):
    """A must clause is asked about one by one. The other two tiers are summed in a note each."""
    found = []
    for row in rows:
        found += ctx.check("clause", row, name=name)
    return found + ctx.check("tiers", {
        "name": name,
        "wanted": [row["clause"] for row in rows if row["tier"] == "wanted" and row["status"] in OPEN],
        "won": [row["clause"] for row in rows if row["tier"] == "jackpot" and row["status"] == "agreed"]})


def agreement(ctx, args):
    """The flags on the agreement with one partner: the twenty clauses by tier, and the limits of exclusivity."""
    partner = partner_of(ctx, args.partner)
    rows, lang, model = clause_rows(ctx, partner), ctx.lang, partner.get("exclusivity")
    tiers = []
    for tier in ctx.tables["tiers"]:
        mine = [row for row in rows if row["tier"] == tier["id"]]
        tiers.append({"id": tier["id"], "name": tier[lang], "guide": tier["guide_" + lang], "use": tier["use_" + lang],
                      "agreed": sum(1 for row in mine if row["status"] == "agreed"), "of": len(mine),
                      "clauses": [{"id": row["id"], "name": row["clause"][lang], "status": row["status"]} for row in mine]})
    return {"partner": partner["id"], "name": partner["name"],
            "exclusivity": kit.localized(ledger.item(ctx.tables["exclusivity"], model), lang) if model else None,
            "bounds": ctx.rows("bounds"), "tiers": tiers,
            "findings": (clause_findings(ctx, rows, partner["name"]) + ctx.check("agreement", partner_view(ctx, partner))
                         + defense(ctx, "agreement"))}


def brief(ctx, args):
    """The brief for the venture's lawyer on one agreement: business guidelines and risks, and not one word of a clause."""
    partner = partner_of(ctx, args.partner)
    rows, view, lang, unset = clause_rows(ctx, partner), partner_view(ctx, partner), ctx.lang, ctx.t("doc.unset")
    model, aims = partner.get("exclusivity"), partner.get("aims", [])
    deal = {"type": ctx.name("types", partner["type"]) if partner.get("type") else unset,
            "territory": partner.get("territory") or unset,
            "exclusivity": ctx.name("exclusivity", model) if model else ctx.t("doc.non_exclusive"),
            "accounts": ", ".join(view["named_accounts"] or []) or unset}
    rest = []
    for row in rows:
        if row["tier"] != "must":
            status = ctx.name("clause_statuses", row["status"])
            if row["id"] in aims:
                status = ctx.t("doc.aim", status=status)
            rest.append([row["clause"][lang], ctx.name("tiers", row["tier"]), row["why"][lang], status])
    blocks = [("h1", ctx.t("doc.brief_title", name=partner["name"])), ("p", ctx.t("doc.disclaimer")),
              ("h2", ctx.t("doc.deal")), ("ul", [ctx.t("doc.line_" + name, value=deal[name]) for name in DEAL]),
              ("h2", ctx.t("doc.must")),
              ("table", [ctx.t("doc.col_clause"), ctx.t("doc.col_why"), ctx.t("doc.col_status")],
               [[row["clause"][lang], row["why"][lang], ctx.name("clause_statuses", row["status"])]
                for row in rows if row["tier"] == "must"]),
              ("h2", ctx.t("doc.rest")),
              ("table", [ctx.t("doc.col_clause"), ctx.t("doc.col_tier"), ctx.t("doc.col_why"), ctx.t("doc.col_status")], rest),
              ("h2", ctx.t("doc.bounds")), ("ul", [row["text"] for row in ctx.rows("bounds")])]
    if view["broker"]:
        blocks += [("h2", ctx.t("doc.compliance")),
                   ("ul", [ctx.t("doc.rule_line", rule=row[lang],
                                 state=ctx.t("doc.yes" if partner.get(row["field"]) is True else "doc.not_yet"))
                           for row in ctx.tables["compliance"]])]
    notes = defense(ctx, "agreement")
    if notes:
        blocks += [("h2", ctx.t("doc.defense")), ("p", notes[0]["params"]["note"][lang])]
    blocks += [("h2", ctx.t("doc.flex")),
               ("ul", [ctx.t("doc.flex_yes", value=partner.get("flex_yes") or unset),
                       ctx.t("doc.flex_no", value=partner.get("flex_no") or unset)]),
               ("h2", ctx.t("doc.questions")), ("p", partner.get("lawyer_questions") or ctx.t("doc.unknown"))]
    found = clause_findings(ctx, rows, partner["name"]) + ctx.check("agreement", view) + ctx.check("brief", partner)
    return {"blocks": blocks, "findings": found}


def trial(ctx, args):
    """The plan of a trial period with one partner: ninety days, not exclusive, a defined list of customers, one goal."""
    partner = partner_of(ctx, args.partner)
    days, start, unset = ctx.tables["settings"]["trial_days"], partner.get("trial_start"), ctx.t("doc.unset")
    view = dict(partner, trial_end=st.shift(start, days) if start else None)
    blocks = [("h1", ctx.t("doc.trial_title", name=partner["name"])), ("p", ctx.t("doc.trial_frame", days=days)),
              ("ul", [ctx.t("doc.trial_start", value=start or unset), ctx.t("doc.trial_end", value=view["trial_end"] or unset),
                      ctx.t("doc.trial_accounts", value=", ".join(partner.get("trial_accounts", [])) or unset),
                      ctx.t("doc.trial_goal", value=partner.get("trial_goal") or unset)]),
              ("h2", ctx.t("doc.trial_rhythm")),
              ("table", [ctx.t("doc.col_when"), ctx.t("doc.col_does"), ctx.t("doc.col_output")],
               [[row["text"], row["does"], row["output"]] for row in ctx.rows("cadence")]),
              ("h2", ctx.t("doc.trial_measures")),
              ("ul", [ctx.t("doc.measure_line", name=row["text"], why=row["why"]) for row in ctx.rows("metrics")]),
              ("h2", ctx.t("doc.trial_close")), ("p", ctx.t("doc.trial_decision"))]
    return {"blocks": blocks, "findings": ctx.check("trial", view)}


def report(ctx, args):
    """File the monthly numbers of one partner, or list what was filed."""
    partner = partner_of(ctx, args.partner)
    path = "indirect.reports.%s" % partner["id"]
    if args.pairs:
        filed = ledger.add(ledger.rows_at(ctx.data, path), ctx.tables["forms"]["report"]["prefix"],
                           ctx.form("report", args.pairs), ctx.today)
        return {"added": filed}
    return {"records": st.get(ctx.data, path) or []}


def channel(ctx, args):
    """A running channel with one partner: the rhythm, the numbers as counts, and the flags."""
    partner = partner_of(ctx, args.partner)
    settings, lang = ctx.tables["settings"], ctx.lang
    reports = sorted(own(ctx, "reports.%s" % partner["id"], []), key=lambda row: row["date"])
    totals = {name: sum((D(row.get(name) or 0) for row in reports), ZERO) for name in NUMBERS}
    last, quarter = (reports[-1] if reports else {}), reports[-3:]
    cycle, active = own(ctx, "readiness", {}).get("cycle_days"), st.days_between(partner.get("signed_on"), ctx.today)
    in_place = partner.get("mechanisms", [])
    view = dict(partner, reports=len(reports), days_active=active,
                weekly=active is not None and active <= settings["weekly_days"],
                limit=cycle * settings["cycles_to_first_deal"] if cycle else None,
                has_deal="first_deal_on" in partner or totals["won"] > ZERO,
                last_meetings=last.get("meetings"), last_date=last.get("date"),
                quarter_user_calls=sum((D(row.get("user_calls") or 0) for row in quarter), ZERO) if len(quarter) == 3 else None,
                absent=[kit.both(row) for row in ctx.tables["mechanisms"] if row["id"] not in in_place])
    return {"partner": partner["id"], "name": partner["name"], "days_active": active, "reports": len(reports),
            "totals": totals, "last": last or None,
            "cadence": ctx.rows("cadence"), "metrics": ctx.rows("metrics"), "rules": ctx.rows("conflict"),
            "mechanisms": [dict(kit.localized(row, lang), in_place=row["id"] in in_place) for row in ctx.tables["mechanisms"]],
            "findings": ctx.check("channel", view) + defense(ctx, "feedback") + defense(ctx, "channel")}


def data_problems(tables, shared, strings):
    """The gate and the reasons for and against going indirect carry conditions, so they are checked like rules."""
    return [problem for name in ("gate", "fits", "misfits") for problem in rules.row_problems(tables[name], name)]


PARTNER = (("--partner",), {"required": True})
PAIRS = (("pairs",), {"nargs": "*", "metavar": "field=value"})
SKILL = kit.Skill(
    name="indirect-gtm", prog="indirect", version=__version__, package_dir=HERE, section="indirect",
    settable=("indirect.",), ledger_commands=("log",), check=data_problems, refer=refer,
    lists={"compare": "compare", "types": "types", "claims": "claims", "compliance": "compliance",
           "exclusivity": "exclusivity", "clauses": "clauses", "incentives": "incentives", "assets": "assets",
           "mechanisms": "mechanisms", "mistakes": "mistakes", "cheatsheet": "cheatsheet"},
    commands=[
        kit.Command("gate", gate),
        kit.Command("fit", fit),
        kit.Command("qualify", qualify, options=[PARTNER]),
        kit.Command("cover", cover, options=[PARTNER, PAIRS], write=True),
        kit.Command("agreement", agreement, options=[PARTNER]),
        kit.Command("brief", brief, options=[PARTNER], document=True),
        kit.Command("trial", trial, options=[PARTNER], document=True),
        kit.Command("report", report, options=[PARTNER, PAIRS], write=True),
        kit.Command("channel", channel, options=[PARTNER]),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
