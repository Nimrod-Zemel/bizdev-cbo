"""The funnel: how far leads get, where they stop and why, which channel brought every deal, and what a customer costs to win.

The engine counts. It reads the leads and the effort log that every skill
writes to, and shows them as a funnel: stages in counts and never a
percentage alone, the reasons leads were stopped, the trace from every deal
back to its channel, and the cost of winning a customer with the founders'
time in it. Which ratio is good enough, which channel to grow and what to
automate stay with the founder.
"""

import os

from . import __version__
from ._core import kit, ledger, referrals, state as st
from ._core.money import D, ZERO, positive, quantize

HERE = os.path.dirname(os.path.abspath(__file__))
REPEATS = 2


def setup_of(ctx):
    return st.get(ctx.data, "funnel.setup") or {}


def unmeasured(ctx):
    return sum(1 for action in ctx.data.get("actions", []) if action.get("minutes") is None)


def stage_rows(ctx, leads):
    """For every stage in order: who got that far, who went on, who is there now, who stopped there and why, and the effort."""
    ids = {lead["id"] for lead in leads}
    data = dict(ctx.data, leads=leads, actions=[action for action in ctx.data.get("actions", []) if action.get("lead") in ids])
    effort = {group["key"]: group for group in ledger.effort(data, "stage")}
    reached = ledger.reached(data, ctx.shared)
    onward = [row["reached"] for row in reached[1:]] + [None]
    rows = []
    for row, went_on in zip(reached, onward):
        stage, spent = ledger.item(ctx.shared["stages"], row["stage"]), effort.get(row["stage"], {})
        rows.append({"id": row["stage"], "name": stage[ctx.lang], "enter": stage["enter_" + ctx.lang],
                     "reached": row["reached"], "went_on": went_on, "now": row["now"], "stopped": row["stopped"],
                     "reasons": row["reasons"], "actions": spent.get("count", 0), "minutes": spent.get("minutes", ZERO),
                     "cost": spent.get("cost", ZERO)})
    return rows


def _stage(ctx, row):
    return kit.both(ledger.item(ctx.shared["stages"], row["id"]))


def _counted(ctx, table, counts):
    """The rows of a table that were counted, each with its count, as text in every language."""
    return [{code: "%s: %d" % (row[code], counts[row["id"]]) for code in kit.LANGS}
            for row in ctx.vocab[table] if row["id"] in counts]


def picture(ctx, args):
    """The funnel in counts: every stage, who went on, who stopped and why, and where the effort went."""
    leads, sides = ctx.data.get("leads", []), setup_of(ctx).get("sides", [])
    rows = stage_rows(ctx, leads)
    drop, heavy = max(rows, key=lambda row: row["stopped"]), max(rows, key=lambda row: row["minutes"])
    at_deal = ledger.stage_ids(ctx.shared).index("deal")
    deals = sum(1 for lead in leads if ledger.deal_counts(lead, ctx.shared))
    referred = [lead for lead in leads if lead.get("referred_by")]
    summary = {
        "leads": len(leads), "deals": deals, "referred": len(referred), "unmeasured": unmeasured(ctx),
        "drop": dict(drop, stage=_stage(ctx, drop), reasons=_counted(ctx, "stop_reasons", drop["reasons"])),
        "heavy": dict(heavy, stage=_stage(ctx, heavy)),
        "promised": [lead["name"] for lead in leads
                     if ledger.furthest(lead, ctx.shared) >= at_deal and not ledger.deal_counts(lead, ctx.shared)],
        "unsided": [lead["name"] for lead in leads if sides and lead.get("segment") not in sides]}
    return {"leads": len(leads), "deals": deals, "stages": rows,
            "sides": [{"segment": side, "stages": stage_rows(ctx, [lead for lead in leads if lead.get("segment") == side])}
                      for side in sides],
            "loop": {"referred": len(referred), "by": sorted({ctx.lead(lead["referred_by"])["name"] for lead in referred})},
            "findings": ctx.check("picture", summary)}


def why(ctx, args):
    """The "why not": every lead the founder stopped, by reason, with the stage it stopped at."""
    stopped = [lead for lead in ctx.data.get("leads", []) if "stopped" in lead]
    groups = []
    for reason in ctx.shared["stop_reasons"]:
        mine = [lead["stopped"] for lead in stopped if lead["stopped"]["reason"] == reason["id"]]
        names = [lead["name"] for lead in stopped if lead["stopped"]["reason"] == reason["id"]]
        groups.append({"id": reason["id"], "name": reason[ctx.lang], "count": len(mine),
                       "leads": [{"name": name, "stage": ctx.name("stages", stop["at_stage"]),
                                  "kind": ctx.name("stop_kinds", stop["kind"]), "note": stop.get("note"),
                                  "revisit": stop.get("revisit")} for name, stop in zip(names, mine)]})
    top = max(groups, key=lambda group: group["count"])
    summary = {"top": {"reason": kit.both(ledger.item(ctx.shared["stop_reasons"], top["id"])), "count": top["count"]},
               "bare": [lead["name"] for lead in stopped if not lead["stopped"].get("note")]}
    return {"stopped": len(stopped), "reasons": groups, "findings": ctx.check("why", summary)}


def deal_day(lead, shared):
    """The date a lead first reached the deal stage."""
    order = ledger.stage_ids(shared)
    return [step["date"] for step in lead["history"] if order.index(step["stage"]) >= order.index("deal")][0]


def trace(ctx, args):
    """Every deal that counts, traced back to the channel and the source that brought it."""
    leads = ctx.data.get("leads", [])
    deals = [lead for lead in leads if ledger.deal_counts(lead, ctx.shared)]
    rows = [{"lead": lead["id"], "name": lead["name"], "channel": ctx.name("channels", lead["channel"]),
             "source": ctx.name("sources", lead["source"]),
             "days": st.days_between(lead["history"][0]["date"], deal_day(lead, ctx.shared)),
             "path": [ctx.name("stages", stage) for stage in ledger.path_of(lead)]} for lead in deals]
    channels = [{"id": channel["id"], "name": channel[ctx.lang],
                 "leads": sum(1 for lead in leads if lead["channel"] == channel["id"]),
                 "deals": sum(1 for lead in deals if lead["channel"] == channel["id"])}
                for channel in ctx.shared["channels"] if any(lead["channel"] == channel["id"] for lead in leads)]
    winners = [channel["name"] for channel in channels if channel["deals"]]
    summary = {"deals": len(deals), "channels": len(winners), "only": winners[0] if winners else None}
    return {"deals": rows, "channels": channels, "findings": ctx.check("trace", summary)}


def cost_row(ctx, leads, hour):
    """What a set of leads took, and what each of its deals cost when an hour of a founder has a price."""
    deals = sum(1 for lead in leads if ledger.deal_counts(lead, ctx.shared))
    spent = ledger.spend(ctx.data, {lead["id"] for lead in leads}, hour)
    each = quantize(spent["total"] / deals) if spent["total"] is not None and deals else None
    return {"leads": len(leads), "deals": deals, "minutes": spent["minutes"], "paid": spent["cost"],
            "total": spent["total"], "per_deal": each}


def channel_rows(ctx, hour, value):
    """Every channel that has leads: what it took, what each of its deals cost, and the flags on it."""
    leads, channels, found = ctx.data.get("leads", []), [], []
    for channel in ctx.shared["channels"]:
        mine = [lead for lead in leads if lead["channel"] == channel["id"]]
        if mine:
            row = dict(cost_row(ctx, mine, hour), id=channel["id"], name=channel[ctx.lang])
            channels.append(row)
            found += ctx.check("channel", dict(row, label=kit.both(channel), value=value))
    return channels, found


def cost(ctx, args):
    """What a customer costs to win, by channel: money paid out and the founders' time, over the deals that count."""
    setup, leads = setup_of(ctx), ctx.data.get("leads", [])
    hour, value = positive(setup.get("hour_cost")), positive(setup.get("lifetime_value"))
    channels, found = channel_rows(ctx, hour, value)
    overall = cost_row(ctx, leads, hour)
    summary = dict(overall, hour_cost=hour, value=value, unmeasured=unmeasured(ctx),
                   loose=sum(1 for action in ctx.data.get("actions", []) if not action.get("lead")))
    st.put(ctx.data, "funnel.acquisition", {"as_of": ctx.today, "hour_cost": hour, "per_deal": overall["per_deal"],
                                            "channels": {row["id"]: row["per_deal"] for row in channels}})
    return {"hour_cost": hour, "lifetime_value": value, "overall": overall, "channels": channels,
            "findings": ctx.check("cost", summary) + found}


def refer(ctx):
    """What this skill refers onward: a channel where winning a customer costs more than the lifetime value given."""
    setup = setup_of(ctx)
    flags = channel_rows(ctx, positive(setup.get("hour_cost")), positive(setup.get("lifetime_value")))[1]
    return referrals.from_findings(ctx.tables["refers"], flags)


def repeats(ctx, args):
    """Actions of one kind that repeat at one stage: the candidates for a fixed process."""
    groups = {}
    for action in ctx.data.get("actions", []):
        key = (action.get("stage"), action["kind"])
        group = groups.setdefault(key, {"stage": action.get("stage"), "kind": action["kind"], "count": 0, "minutes": ZERO})
        group["count"] += 1
        group["minutes"] += D(action.get("minutes") or 0)
    picked = sorted((group for group in groups.values() if group["count"] >= REPEATS),
                    key=lambda group: (-group["minutes"], -group["count"], group["kind"]))
    rows = [dict(group, kind_name=ctx.name("action_kinds", group["kind"]),
                 stage_name=ctx.name("stages", group["stage"]) if group["stage"] else None) for group in picked]
    return {"candidates": rows, "findings": ctx.check("repeats", {"count": len(rows)})}


SKILL = kit.Skill(
    name="funnel-pipeline", prog="funnel", version=__version__, package_dir=HERE, section="funnel", settable=("funnel.",),
    ledger_commands=("lead", "move", "stop", "log"), refer=refer,
    lists={"model": "model", "terms": "terms", "stages": "stages", "reasons": "stop_reasons", "channels": "channels"},
    commands=[
        kit.Command("picture", picture),
        kit.Command("why", why),
        kit.Command("trace", trace),
        kit.Command("cost", cost, write=True),
        kit.Command("repeats", repeats),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
