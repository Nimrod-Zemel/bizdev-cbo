"""Coalition selling: who has to say yes, where each of them stands, and what colour the deal is.

The engine keeps a map of seven figures for every deal with an organization,
the objections as they were heard, and the plan to signature. It names the
empty rows and sets the colour of the deal by the guide's fifteen conditions,
from the map and never from how a meeting felt. Whether to go on with a deal
stays with the founder.
"""

import os

from . import __version__
from ._core import kit, ledger, rules, state as st

HERE = os.path.dirname(os.path.abspath(__file__))
MET, COMMITTED = 3, 5
VETO_HOLDERS = ("gatekeeper", "procurement")
BUDGET = ("budget_line", "budget_owner", "budget_year")
SEAT = ("name", "stance", "paid", "cares", "heard", "via", "next", "due", "touch")
MAP_COLUMNS = ("figure", "who", "stance", "cares", "heard", "via", "next")
PLAN_COLUMNS = ("number", "what", "ours", "theirs", "due", "status")


def _at(ctx, part, lead, default):
    return st.get(ctx.data, "coalition.%s.%s" % (part, lead["id"])) or default


def rows(ctx, lead):
    """The seven rows of the map, in the guide's order.

    A row with no name that was not marked as verified vacant is empty. Level 5
    means paid in currency, so a committed row with no currency named counts as 4.
    """
    seats, listed = _at(ctx, "maps", lead, {}), []
    for figure in ctx.tables["figures"]:
        seat = seats.get(figure["id"], {})
        named, vacant = bool(seat.get("name")), seat.get("vacant") is True
        level = 0
        if named:
            level = seat["stance"]
            if level == COMMITTED and not seat.get("paid"):
                level = COMMITTED - 1
        listed.append(dict(seat, figure=figure["id"], figure_name=kit.both(figure), named=named, vacant=vacant,
                           empty=not named and not vacant, level=level))
    return listed


def met(row):
    """A figure counts as met from level 3. A row that was verified vacant has nobody to meet."""
    return row["vacant"] or row["level"] >= MET


def shown(ctx, row):
    """A row of the map as a command prints it."""
    seat = {key: row[key] for key in SEAT if key in row}
    return dict(seat, figure=row["figure"], figure_name=row["figure_name"][ctx.lang], vacant=row["vacant"],
                empty=row["empty"], level=row["level"])


def step_view(step, today):
    """A row of the plan with its state: done, blocked, late or open, in that order."""
    if step.get("done_on"):
        status = "done"
    elif step.get("blocker"):
        status = "blocked"
    elif step.get("due") and step["due"] < today:
        status = "late"
    else:
        status = "open"
    return dict(step, status=status)


def topics_of(objections):
    """How many times each objection was heard. A topic in another letter case is the same objection."""
    counts = {}
    for entry in objections:
        topic = entry["topic"].strip()
        counts.setdefault(topic.casefold(), {"topic": topic, "count": 0})["count"] += 1
    return list(counts.values())


def objection_view(ctx, entry):
    """An objection with the form its figure is answered in, and the form it was answered in."""
    figure = ledger.item(ctx.tables["figures"], entry["figure"])
    view = dict(entry, figure_name=kit.both(figure), expected=figure.get("answer"))
    for key, name in (("expected", "expected_name"), ("answered_in", "given_name")):
        if view.get(key):
            view[name] = kit.both(ledger.item(ctx.tables["answer_forms"], view[key]))
    return view


def facts(ctx, lead):
    """Everything the conditions of the light and the rules ask about one deal."""
    deal, seats = _at(ctx, "deals", lead, {}), rows(ctx, lead)
    steps = [step_view(step, ctx.today) for step in _at(ctx, "plans", lead, [])]
    objections = _at(ctx, "objections", lead, [])
    by = {row["figure"]: row for row in seats}
    named = [row for row in seats if row["named"]]
    vias = [row["via"].strip() for row in named if row["figure"] != "champion" and row.get("via")]
    covered = {figure for step in steps for figure in step.get("figures", [])}
    counts = [topic["count"] for topic in topics_of(objections)]
    test = ctx.tables["champion_test"]
    view = ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today)
    view.update(deal)
    view.update(
        meetings=deal.get("meetings", view["conversations"]),
        champion=by["champion"]["level"], buyer=by["buyer"]["level"],
        champion_named=by["champion"]["named"], buyer_named=by["buyer"]["named"],
        empty=[row["figure_name"] for row in seats if row["empty"]],
        unaware=[row["figure_name"] for row in seats if row["level"] == 1],
        supporting=[row["figure_name"] for row in seats if row["level"] == COMMITTED - 1],
        stepless=[row["figure_name"] for row in named if row["level"] < COMMITTED and not row.get("next")],
        threads=sum(1 for row in seats if row["level"] >= MET),
        veto_holders_met=all(met(by[name]) for name in VETO_HOLDERS),
        users_met=met(by["user"]),
        blocker_named=not by["blocker"]["empty"],
        blocker_settled=by["blocker"]["vacant"] or (by["blocker"]["named"] and deal.get("blocker_neutralized") is True),
        single_via=vias[0] if len(vias) >= 2 and len({via.casefold() for via in vias}) == 1 else None,
        untested=[kit.both(row) for row in test if deal.get(row["field"]) is None],
        lacking=[kit.both(row) for row in test if row["kind"] == "criterion" and deal.get(row["field"]) is False],
        plan_rows=len(steps),
        plan_named=bool(steps) and all(step.get("theirs") and step.get("due") for step in steps),
        on_time=sum(1 for step in steps if step["status"] == "done" and step.get("due") and step["done_on"] <= step["due"]),
        late_steps=sum(1 for step in steps if step["status"] == "late"),
        outside=[row["figure_name"] for row in named if steps and row["figure"] not in covered],
        budget_named=all(deal.get(key) for key in BUDGET),
        relayed=any(entry["heard"] == "relayed" and entry.get("settled") is not True for entry in objections),
        repeats=max(counts) if counts else None,
        days_since_success=st.days_between(deal.get("proof_success"), ctx.today))
    return view, seats, steps, objections


def verdict(ctx, view):
    """The colour of a deal: red when a red condition holds, green when every green one holds and no yellow one does."""
    light = ctx.tables["light"]
    held = {row["id"]: rules.meets(row, view, ctx.today) for row in light}
    signs = {color: [row for row in light if row["color"] == color and held[row["id"]]] for color in ("red", "yellow")}
    missing = [row for row in light if row["color"] == "green" and not held[row["id"]]]
    if signs["red"]:
        color = "red"
    elif missing or signs["yellow"]:
        color = "yellow"
    else:
        color = "green"
    return {"color": color, "held": held, "missing": [kit.line(row) for row in missing],
            "signs": [kit.line(row) for row in signs.get(color, [])]}


def since(ctx, lead, color):
    """The date from which the deal has had this colour, by the last check that was saved."""
    kept = _at(ctx, "lights", lead, {})
    return kept["since"] if kept.get("color") == color else ctx.today


def step_findings(ctx, steps):
    found = []
    for step in steps:
        found += ctx.check("step", step)
    return found


def review(ctx, lead):
    """One deal in full: the map, the colour and every flag."""
    view, seats, steps, objections = facts(ctx, lead)
    light = verdict(ctx, view)
    began = since(ctx, lead, light["color"])
    state = {"name": lead["name"], "color": light["color"], "days": st.days_between(began, ctx.today),
             "missing": light["missing"], "signs": light["signs"]}
    found = ctx.check("scope", view) + ctx.check("color", state) + ctx.check("deal", view)
    for row in seats:
        found += ctx.check("seat", row)
    for entry in objections:
        found += ctx.check("objection", objection_view(ctx, entry))
    for topic in topics_of(objections):
        found += ctx.check("topic", topic, name=lead["name"])
    return {"view": view, "seats": seats, "steps": steps, "objections": objections, "light": light, "since": began,
            "findings": found + step_findings(ctx, steps)}


def check(ctx, args):
    """The colour of one deal, and every flag on its map, its objections and its plan."""
    lead = ctx.lead(args.lead)
    result = review(ctx, lead)
    view, light, lang = result["view"], result["light"], ctx.lang
    ledger.node_at(ctx.data, "coalition.lights")[lead["id"]] = {"color": light["color"], "since": result["since"]}
    by = {row["figure"]: row for row in result["seats"]}
    return {"lead": lead["id"], "name": lead["name"], "color": light["color"], "light": ctx.name("lights", light["color"]),
            "since": result["since"], "meetings": view["meetings"],
            "mapped": [row[lang] for row in ctx.tables["mapped"] if not rules.meets(row, view, ctx.today)],
            "conditions": [{"id": row["id"], "color": row["color"], "text": row[lang], "holds": light["held"][row["id"]]}
                           for row in ctx.tables["light"]],
            "seats": [shown(ctx, row) for row in result["seats"]],
            "threads": [dict(kit.localized(thread, lang), met=met(by[thread["id"]])) for thread in ctx.tables["threads"]],
            "plan": {"rows": view["plan_rows"], "late": view["late_steps"], "on_time": view["on_time"]},
            "topics": topics_of(result["objections"]),
            "findings": result["findings"]}


def _who(ctx, row):
    if row["named"]:
        return row["name"]
    return ctx.t("doc.vacant") if row["vacant"] else ctx.t("doc.empty")


def _stance(ctx, row):
    if not row["named"]:
        return ""
    key = "doc.stance" if row["level"] == row["stance"] else "doc.stance_uncounted"
    return ctx.t(key, stance=row["stance"], name=ctx.name("stances", str(row["stance"])))


def _next(ctx, row):
    if row.get("next") and row.get("due"):
        return ctx.t("doc.step_by", step=row["next"], due=row["due"])
    return row.get("next", "")


def coalition_map(ctx, args):
    """The map of one deal as a page: the seven rows, the colour and why, what a full map still lacks, and the scale."""
    lead = ctx.lead(args.lead)
    result = review(ctx, lead)
    view, light, lang = result["view"], result["light"], ctx.lang
    lacking = [row[lang] for row in ctx.tables["mapped"] if not rules.meets(row, view, ctx.today)]
    why = [row[lang] for row in light["signs"]] + [ctx.t("doc.missing_green", text=row[lang]) for row in light["missing"]]
    table = [[row["figure_name"][lang], _who(ctx, row), _stance(ctx, row), row.get("cares", ""), row.get("heard", ""),
              row.get("via", ""), _next(ctx, row)] for row in result["seats"]]
    blocks = [("h1", ctx.t("doc.map_title", name=lead["name"])),
              ("p", ctx.t("doc.map_line", date=ctx.today, light=ctx.name("lights", light["color"]), since=result["since"])),
              ("table", [ctx.t("doc.col_" + name) for name in MAP_COLUMNS], table),
              ("h2", ctx.t("doc.why")),
              ("ul", why) if why else ("p", ctx.t("doc.all_green")),
              ("h2", ctx.t("doc.mapped")),
              ("ul", lacking) if lacking else ("p", ctx.t("doc.mapped_full")),
              ("h2", ctx.t("doc.scale")),
              ("ol", [ctx.t("doc.scale_line", name=row["text"], means=row["means"]) for row in ctx.rows("stances")])]
    return {"blocks": blocks, "findings": result["findings"]}


def plan(ctx, args):
    """The Mutual Action Plan of one deal as a page to share with the champion."""
    lead = ctx.lead(args.lead)
    steps = facts(ctx, lead)[2]
    table = [[str(number), step["what"], step.get("ours", ""), step.get("theirs", ""), step.get("due", ""),
              ctx.name("step_statuses", step["status"])] for number, step in enumerate(steps, 1)]
    blocks = [("h1", ctx.t("doc.plan_title", name=lead["name"])), ("p", ctx.t("doc.plan_line", date=ctx.today)),
              ("table", [ctx.t("doc.col_" + name) for name in PLAN_COLUMNS], table)]
    return {"blocks": blocks, "findings": step_findings(ctx, steps)}


def seat(ctx, args):
    """Show the rows of a map, or fill one. A row holds a name with a stance, or is marked as verified vacant."""
    lead = ctx.lead(args.lead)
    if args.figure is None:
        if args.pairs:
            raise st.StateError("name the row to fill: --figure")
        return {"seats": [shown(ctx, row) for row in rows(ctx, lead)]}
    ledger.item(ctx.tables["figures"], args.figure)
    if args.pairs:
        seats = ledger.node_at(ctx.data, "coalition.maps.%s" % lead["id"])
        record = dict(seats.get(args.figure, {}), **ctx.form("seat", args.pairs))
        if record.get("vacant") and record.get("name"):
            raise st.StateError("a row is vacant or it has a name: give vacant=no together with the name")
        if record.get("name") and "stance" not in record:
            raise st.StateError("a row with a name needs a stance from 1 to 5")
        seats[args.figure] = dict(record, updated=ctx.today)
    return {"seat": [shown(ctx, row) for row in rows(ctx, lead) if row["figure"] == args.figure][0]}


def figure(ctx, args):
    """One figure in full: what it cares about and fears, how to recruit it, what to ask, and its objections."""
    row = ledger.item(ctx.tables["figures"], args.id)
    profile = kit.localized(row, ctx.lang)
    if "answer" in row:
        profile["answer"] = ctx.name("answer_forms", row["answer"])
    return {"figure": profile,
            "discovery": [entry["ask"] for entry in ctx.tables["discovery"] if entry["figure"] == args.id],
            "notes": [entry[ctx.lang] for entry in ctx.tables["figure_notes"] if entry["figure"] == args.id],
            "objections": [kit.localized(entry, ctx.lang) for entry in ctx.tables["bank"] if entry["figure"] == args.id],
            "findings": []}


def sales_kit(ctx, args):
    """The five items the champion forwards, who each goes to on this map, and what the objections add to the FAQ."""
    lead = ctx.lead(args.lead)
    by = {row["figure"]: row for row in rows(ctx, lead)}
    objections = _at(ctx, "objections", lead, [])
    items = [dict(kit.localized(item, ctx.lang), recipient=by[item["figure"]].get("name") if item["figure"] else None)
             for item in ctx.tables["kit"]]
    return {"items": items, "rules": ctx.rows("kit_rules"),
            "faq": [topic for topic in topics_of(objections) if topic["count"] >= 2],
            "answers": [{"topic": entry["topic"], "figure": ctx.name("figures", entry["figure"]), "answer": entry["answer"]}
                        for entry in objections if entry.get("answer")],
            "findings": []}


def deals(ctx, args):
    """Every deal that has a map, with its colour. Only a green deal is counted."""
    mapped, listed = st.get(ctx.data, "coalition.maps") or {}, []
    for lead in ctx.data.get("leads", []):
        if lead["id"] in mapped:
            view = facts(ctx, lead)[0]
            color = verdict(ctx, view)["color"]
            listed.append({"lead": lead["id"], "name": lead["name"], "color": color, "light": ctx.name("lights", color),
                           "since": since(ctx, lead, color), "empty": len(view["empty"]),
                           "mapped": all(rules.meets(row, view, ctx.today) for row in ctx.tables["mapped"])})
    return {"deals": listed, "counted": [row["name"] for row in listed if row["color"] == "green"], "findings": []}


def data_problems(tables, shared, strings):
    """The conditions of the light and of a full map are data, so they are checked like the rule tables."""
    colors = ledger.ids(tables["lights"])
    return (rules.row_problems(tables["light"], "light") + rules.row_problems(tables["mapped"], "mapped")
            + ["light row %s has an unknown colour" % row["id"] for row in tables["light"] if row["color"] not in colors])


LEAD = (("--lead",), {"required": True})
SKILL = kit.Skill(
    name="coalition-selling", prog="coalition", version=__version__, package_dir=HERE, section="coalition",
    settable=("coalition.",), ledger_commands=("lead", "next", "log", "talk"), check=data_problems,
    lists={"figures": "figures", "stances": "stances", "sizes": "sizes", "protocol": "protocol", "handling": "handling",
           "indecision": "indecision", "template": "template", "alignment": "alignment", "limits": "not_happening",
           "mistakes": "mistakes", "cheatsheet": "cheatsheet", "postmortem": "postmortem"},
    commands=[
        kit.Command("seat", seat, write=True,
                    options=[LEAD, (("--figure",), {}), (("pairs",), {"nargs": "*", "metavar": "field=value"})]),
        kit.Command("figure", figure, options=[(("--id",), {"required": True})]),
        kit.Command("check", check, options=[LEAD], write=True),
        kit.Command("map", coalition_map, options=[LEAD], document=True),
        kit.Command("plan", plan, options=[LEAD], document=True),
        kit.Command("kit", sales_kit, options=[LEAD]),
        kit.Command("deals", deals),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
