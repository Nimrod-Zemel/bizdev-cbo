"""The super agent: which skill runs when, by the kind of customer and the stage of the venture.

The engine reads two facts, the main kind of customer and the stage of the
venture, and picks a route from a table: the skills in order, and what each is
for at that point. It shows which skills already have something in the venture
file, and which comes next. Three side routes stand outside the table: selling
through a local party, and an Advisory Board for a door opener or for
credibility. It also reads what the other skills refer onward: a finding of one
skill that stands on another skill's ground, with the skill a second table
names for it. The tables pick. The founder decides whether to follow.
"""

import os

from . import __version__
from ._core import kit, ledger, referrals, rules, state as st

HERE = os.path.dirname(os.path.abspath(__file__))
COMPANION = "direct-sales"


def facts(ctx):
    """What the routing table asks about: the kind of customer, the stage, and the answers of the start."""
    profile = ctx.data["venture"]
    return dict(ctx.own().get("start", {}), customer_type=profile.get("customer_type"), stage=profile.get("stage"))


def on_file(ctx, skill):
    """True when the section a skill keeps in the venture file already holds something."""
    return bool(ctx.data.get(ledger.item(ctx.tables["skills"], skill)["section"]))


def steps_of(ctx, row):
    """The steps of a route in order: the skill, its name, and what it is for at this point."""
    return [{"order": number, "skill": step["skill"], "name": ctx.name("skills", step["skill"]), "what": step[ctx.lang]}
            for number, step in enumerate(row["steps"], 1)]


def notes_of(ctx, row):
    return [kit.localized(note, ctx.lang) for note in row["notes"]]


def lines_of(ctx, situation):
    """What the guide says about one kind of customer or one stage of a venture, line by line."""
    return [{"label": row["label_" + ctx.lang], "text": row[ctx.lang]}
            for row in ctx.tables["approach"] + ctx.tables["middle"] if row["of"] == situation]


def referred(ctx):
    """What other skills found that a different skill handles, in the order of the referral table.

    "visited" says the skill a referral points to has written the venture file since. Whether that settled
    it is for the skill that raised the finding to say, the next time it writes.
    """
    view, kept, rows = facts(ctx), referrals.held(ctx.data), []
    for row in ctx.tables["referrals"]:
        if rules.meets(row, view, ctx.today):
            rows += [{"from": source, "to": row["to"], "why": kit.both(row), "about": item.get("about"), "at": date,
                      "visited": row["to"] in since}
                     for source, date, since, item in kept
                     if (source, item["code"], item.get("detail")) == (row["from"], row["code"], row.get("detail"))]
    return rows


def said(value, lang):
    """A text kept in both languages, in the one asked. Anything else as it is."""
    return value[lang] if isinstance(value, dict) else value


def shown(ctx, rows):
    """Referrals as the founder reads them: the two skills by name, the reason, what it is about and the date."""
    return [{"from": row["from"], "from_name": ctx.name("skills", row["from"]), "to": row["to"],
             "to_name": ctx.name("skills", row["to"]), "why": row["why"][ctx.lang], "about": said(row["about"], ctx.lang),
             "at": row["at"], "visited": row["visited"], "on_file": on_file(ctx, row["to"])} for row in rows]


def route(ctx, args):
    """The route of this venture: the skills in order, what each is for now, which comes next, and the side routes."""
    view = facts(ctx)
    fitting = [row for row in ctx.tables["routes"] if rules.meets(row, view, ctx.today)]
    chosen = fitting[0] if fitting else None
    steps, ahead = [], None
    if chosen:
        steps = [dict(step, on_file=on_file(ctx, step["skill"])) for step in steps_of(ctx, chosen)]
        waiting = [(raw, step) for raw, step in zip(chosen["steps"], steps) if not step["on_file"]]
        if waiting:
            raw, ahead = waiting[0]
            view["next"] = {"skill": ahead["skill"], "what": kit.both(raw)}
        view["route"] = kit.both(chosen)
    found = ctx.check("route", view)
    sides = []
    for row in ctx.tables["side_routes"]:
        if rules.meets(row, view, ctx.today):
            sides.append({"id": row["id"], "skill": row["skill"], "name": ctx.name("skills", row["skill"]),
                          "why": row[ctx.lang], "on_file": on_file(ctx, row["skill"])})
            found += ctx.check("side", {"skill": row["skill"], "why": kit.both(row)})
    onward = referred(ctx)
    for row in onward:
        found += ctx.check("referral", row)
    kind, stage = view["customer_type"], view["stage"]
    return {"customer_type": kind, "stage": stage,
            "route": {"id": chosen["id"], "name": chosen[ctx.lang], "notes": notes_of(ctx, chosen)} if chosen else None,
            "steps": steps, "next": ahead, "sides": sides, "referrals": shown(ctx, onward),
            "companion": {"skill": COMPANION, "name": ctx.name("skills", COMPANION),
                          "role": ctx.name("companion", stage) if stage else None},
            "approach": {"customer_type": lines_of(ctx, kind), "stage": lines_of(ctx, stage)}, "findings": found}


def matrix(ctx, args):
    """The whole routing table: every route with the situation it is for, the side routes, and what comes with every stage."""
    names = {row["id"]: row[ctx.lang] for row in ctx.shared["customer_types"] + ctx.shared["venture_stages"]}
    routes = []
    for row in ctx.tables["routes"]:
        wanted = {condition["path"]: condition["value"] for condition in row["when"]}
        routes.append({"id": row["id"], "name": row[ctx.lang], "customer_type": names.get(wanted.get("customer_type")),
                       "stage": names.get(wanted.get("stage")), "steps": steps_of(ctx, row), "notes": notes_of(ctx, row)})
    sides = [{"id": row["id"], "skill": row["skill"], "name": ctx.name("skills", row["skill"]), "why": row[ctx.lang]}
             for row in ctx.tables["side_routes"]]
    onward = [{"id": row["id"], "from": row["from"], "from_name": ctx.name("skills", row["from"]), "to": row["to"],
               "to_name": ctx.name("skills", row["to"]), "why": row[ctx.lang],
               "only_for": [names[condition["value"]] for condition in row["when"]]}
              for row in ctx.tables["referrals"]]
    return {"routes": routes, "sides": sides, "referrals": onward,
            "companion": {"skill": COMPANION, "name": ctx.name("skills", COMPANION), "roles": ctx.rows("companion")},
            "findings": []}


def approach(ctx, args):
    """The first chapter of the sales guide: how the approach changes with the kind of customer and with the stage."""
    def group(table):
        return [{"id": row["id"], "name": row[ctx.lang], "lines": lines_of(ctx, row["id"])} for row in ctx.shared[table]]

    return {"customer_types": group("customer_types"), "stages": group("venture_stages"), "findings": []}


def status(ctx, args):
    """What the venture file already holds: the shared lists, and which skills have something in their section."""
    skills = [{"skill": row["id"], "name": row[ctx.lang], "section": row["section"], "on_file": on_file(ctx, row["id"])}
              for row in ctx.tables["skills"]]
    counts = {name: len(ctx.data.get(name, [])) for name in st.LISTS}
    found = ctx.check("status", dict(counts, anything=any(row["on_file"] for row in skills)))
    return {"skills": skills, "counts": counts, "referrals": shown(ctx, referred(ctx)), "findings": found}


def data_problems(tables, shared, strings):
    """The routing table is checked against itself: its conditions, the skills it names, and one route for every situation."""
    routes, sides, onward = tables["routes"], tables["side_routes"], tables["referrals"]
    found = (rules.row_problems(routes, "routes") + rules.row_problems(sides, "side_routes")
             + rules.row_problems(onward, "referrals"))
    if found:
        return found
    listed = ledger.ids(tables["skills"])
    found += ["a referral names a skill that is not listed: %s" % row["id"] for row in onward
              if row["from"] not in listed or row["to"] not in listed]
    found += ["a referral sends a skill to itself: %s" % row["id"] for row in onward if row["from"] == row["to"]]
    keys = [(row["from"], row["code"], row.get("detail"), row["to"]) for row in onward]
    found += ["a referral is listed twice: %s" % row["id"] for row, key in zip(onward, keys) if keys.count(key) > 1]
    situations = ledger.ids(shared["customer_types"]) + ledger.ids(shared["venture_stages"])
    found += ["a referral is for a situation that does not exist: %s" % row["id"] for row in onward
              if any(condition.get("value") not in situations for condition in row["when"])]
    named = [step["skill"] for row in routes for step in row["steps"]] + [row["skill"] for row in sides] + [COMPANION]
    named += [note["skill"] for row in routes for note in row["notes"] if "skill" in note]
    found += ["a route names a skill that is not listed: %s" % name for name in named if name not in listed]
    found += ["a listed skill is on no route: %s" % name for name in listed if name not in named]
    kinds, stages = ledger.ids(shared["customer_types"]), ledger.ids(shared["venture_stages"])
    for kind in kinds:
        for stage in stages:
            if len([row for row in routes if rules.meets(row, {"customer_type": kind, "stage": stage})]) != 1:
                found.append("the routes do not cover %s at %s exactly once" % (kind, stage))
    if ledger.ids(tables["companion"]) != stages:
        found.append("the companion table does not follow the stages of a venture")
    lines = [row["of"] for row in tables["approach"] + tables["middle"]]
    found += ["a line of the approach is for a situation that does not exist: %s" % name
              for name in lines if name not in kinds + stages]
    found += ["a situation has no line of the approach: %s" % name for name in kinds + stages if name not in lines]
    return found


SKILL = kit.Skill(
    name="bizdev-cbo", prog="cbo", version=__version__, package_dir=HERE, section="cbo", settable=("cbo.",),
    ledger_commands=("log",), check=data_problems, lists={"skills": "skills"}, visits=False,
    commands=[
        kit.Command("route", route),
        kit.Command("matrix", matrix),
        kit.Command("approach", approach),
        kit.Command("status", status),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
