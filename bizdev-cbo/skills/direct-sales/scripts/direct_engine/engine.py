"""Direct sales: where every lead stands, what comes next, and what the effort went on.

The engine keeps the state of every lead and the effort log, and runs the
checks of the direct process: a next step with a date, a Proof of Value with a
measure and an end, a deal that rests on a signature or a payment. Which
customer to chase and when to let go stay with the founder.
"""

import os

from . import __version__
from ._core import kit, ledger, referrals, state as st
from ._core.money import ZERO, positive
from ._core.text import finding

HERE = os.path.dirname(os.path.abspath(__file__))
NAMED = {"phase": "phases", "stage": "stages", "kind": "action_kinds", "channel": "channels"}


def proof_of(ctx, lead):
    return st.get(ctx.data, "pov.engagements.%s" % lead["id"]) or {}


def stage_limit(ctx):
    """The number of days the founder set for a lead in one stage, or nothing."""
    return positive(st.get(ctx.data, "sales.stage_days"))


def lead_facts(ctx, lead):
    """A lead with everything the rules of the direct process ask about."""
    view = ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today)
    pilot = st.get(ctx.data, "pricing.pilot") or {}
    mine = [action for action in ctx.data.get("actions", []) if action.get("lead") == lead["id"]]
    pitches = sorted(action["date"] for action in mine if action["kind"] == "pitch")
    discoveries = sorted(action["date"] for action in mine if action["kind"] == "discovery")
    stages = ledger.stage_ids(ctx.shared)
    proof = proof_of(ctx, lead)
    view.update(
        proof=proof,
        limit=stage_limit(ctx),
        stage_name=kit.both(ledger.item(ctx.shared["stages"], lead["stage"])),
        pitch_first=bool(pitches) and (not discoveries or pitches[0] < discoveries[0]),
        return_named=bool(proof.get("returns") or pilot.get("returns")),
        discount_recorded=pilot.get("discount_documented") is True and pilot.get("list_price") is not None,
        at_deal="stopped" not in lead and stages.index(lead["stage"]) >= stages.index("deal"))
    if lead.get("deal_basis"):
        view["basis_name"] = kit.both(ledger.item(ctx.shared["deal_bases"], lead["deal_basis"]))
    return view


def _row(view):
    row = {"id": view["id"], "name": view["name"], "days_in_stage": view["days_in_stage"],
           "next_step": view.get("next_step"), "overdue": view["overdue"], "signs": view["signs"]}
    if "stopped" in view:
        row["stopped"] = view["stopped"]
    return row


def unmeasured(ctx):
    return sum(1 for action in ctx.data.get("actions", []) if action.get("minutes") is None)


def pipeline(ctx, args):
    """Every lead by stage, with the flags of the direct process."""
    views = [lead_facts(ctx, lead) for lead in ctx.data.get("leads", [])]
    found = []
    for view in views:
        found += ctx.check("scope", view) + ctx.check("lead", view)
    in_sale = [view for view in views if view["open"] and view["phase"] == "sale"]
    summary = {"leads": len(views), "limit": stage_limit(ctx), "in_sale": len(in_sale),
               "only": in_sale[0]["name"] if in_sale else None}
    found += ctx.check("pipeline", summary) + ctx.check("effort", {"unmeasured": unmeasured(ctx)})
    stages = [{"id": stage["id"], "name": stage[ctx.lang], "phase": ctx.name("phases", stage["phase"]),
               "leads": [_row(view) for view in views if view["stage"] == stage["id"] and "stopped" not in view]}
              for stage in ctx.shared["stages"]]
    return {"stages": stages, "stopped": [_row(view) for view in views if "stopped" in view],
            "open": sum(1 for view in views if view["open"]), "limit": summary["limit"], "findings": found}


def refer(ctx):
    """What this skill refers onward: a Proof of Value with no measure or no end, and a free one pricing has not recorded."""
    return referrals.from_findings(ctx.tables["refers"], pipeline(ctx, None)["findings"])


def week(ctx, args):
    """What is due in the coming seven days: next steps, leads to come back to, and leads with no step."""
    horizon = st.shift(ctx.today, 7)
    due, revisit, unplanned = [], [], []
    for lead in ctx.data.get("leads", []):
        who = {"lead": lead["id"], "name": lead["name"]}
        back = st.get(lead, "stopped.revisit")
        if ledger.is_open(lead, ctx.shared):
            step = lead.get("next_step")
            if step is None:
                unplanned.append(who)
            elif step["due"] <= horizon:
                due.append(dict(who, text=step["text"], due=step["due"], overdue=step["due"] < ctx.today))
        elif back is not None and back <= horizon:
            revisit.append(dict(who, revisit=back, reason=ctx.name("stop_reasons", lead["stopped"]["reason"])))
    due.sort(key=lambda row: (row["due"], row["lead"]))
    revisit.sort(key=lambda row: (row["revisit"], row["lead"]))
    return {"from": ctx.today, "to": horizon, "due": due, "revisit": revisit, "unplanned": unplanned, "findings": []}


def _named(ctx, by, key):
    if key is None:
        return None
    if by == "lead":
        return ctx.lead(key)["name"]
    return ctx.name(NAMED[by], key) if by in NAMED else key


def effort(ctx, args):
    """The effort log summed one way, and the kinds of action that repeat."""
    groups = [dict(group, name=_named(ctx, args.by, group["key"])) for group in ledger.effort(ctx.data, args.by)]
    kinds = ledger.effort(ctx.data, "kind")
    repeats = [{"kind": group["key"], "name": ctx.name("action_kinds", group["key"]), "count": group["count"],
                "minutes": group["minutes"]} for group in kinds if group["count"] >= 2]
    total = {"count": sum(group["count"] for group in kinds),
             "minutes": sum((group["minutes"] for group in kinds), ZERO),
             "cost": sum((group["cost"] for group in kinds), ZERO)}
    return {"by": args.by, "groups": groups, "total": total, "repeats": repeats,
            "findings": ctx.check("effort", {"unmeasured": unmeasured(ctx)})}


def cutter(ctx, args):
    """The stage paths of the deals that closed, and which of them repeated."""
    paths = ledger.paths(ctx.data, ctx.shared)
    found = [finding("path_repeats", "note", deals=path["deals"],
                     path=[kit.both(ledger.item(ctx.shared["stages"], stage)) for stage in path["path"]])
             for path in paths if path["deals"] >= 2]
    return {"deals": sum(path["deals"] for path in paths),
            "paths": [{"deals": path["deals"], "stages": path["path"],
                       "path": [ctx.name("stages", stage) for stage in path["path"]]} for path in paths],
            "findings": found}


def guard_move(ctx, lead, stage):
    """A lead does not enter a Proof of Value without a success measure and an end date."""
    proof = proof_of(ctx, lead)
    return ctx.check("move", {"name": lead["name"], "to": stage, "ready": bool(proof.get("kpi") and proof.get("end"))})


SKILL = kit.Skill(
    name="direct-sales", prog="direct", version=__version__, package_dir=HERE, section="sales", settable=("sales.",),
    ledger_commands=("lead", "move", "next", "stop", "log", "talk"),
    lists={"conduct": "conduct", "process": "process", "stages": "stages"},
    on_move=guard_move, refer=refer,
    commands=[
        kit.Command("pipeline", pipeline),
        kit.Command("week", week),
        kit.Command("effort", effort, options=[(("--by",), {"default": "phase", "choices": ["phase", "stage", "lead", "channel", "kind", "who"]})]),
        kit.Command("cutter", cutter),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
