"""The customer profile as a living document, and the market friction that sharpens it.

The engine keeps every criterion with its source and its date, counts the
conversations behind the profile, and records which signs a customer gave:
time, resources, reputation or money. It never rules what the profile is. The
profile is a process, and the founder decides when it is sharp enough.
"""

import os

from . import __version__
from ._core import kit, ledger, referrals, state as st

HERE = os.path.dirname(os.path.abspath(__file__))


def talks_of(ctx):
    return ctx.data.get("conversations", [])


def criteria(ctx):
    """The criteria of the profile: the ones in force, and the ones that were retired."""
    rows = st.get(ctx.data, "icp.criteria") or []
    return ([row for row in rows if row.get("status") != "retired"],
            [row for row in rows if row.get("status") == "retired"])


def support(ctx, row):
    """How many conversations were recorded as supporting one criterion."""
    return sum(1 for talk in talks_of(ctx) if row["id"] in talk.get("supports", []))


def profile_facts(ctx):
    """What the rules ask about the profile: its size, what nothing supports, and whether a conversation is newer than it."""
    live, retired = criteria(ctx)
    stamps = [row.get("updated") or row["created"] for row in live + retired]
    reviewed = st.get(ctx.data, "icp.reviewed")
    if st.is_date(reviewed):
        stamps.append(reviewed)
    changed = max(stamps) if stamps else None
    last_talk = max((talk["date"] for talk in talks_of(ctx)), default=None)
    return {"live": live, "retired": retired, "active": len(live), "talks": len(talks_of(ctx)),
            "unsupported": [row["id"] for row in live if support(ctx, row) == 0],
            "changed": changed, "last_talk": last_talk,
            "stale": last_talk is not None and (changed is None or last_talk > changed)}


def _counted(names, unmarked):
    """Names with how often each appears, the most common first. A missing name is counted as not marked."""
    counts = {}
    for name in names:
        counts[name or unmarked] = counts.get(name or unmarked, 0) + 1
    return [[name, count] for name, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))]


def profile(ctx, args):
    """The living profile as a document, with what is asked about it."""
    facts = profile_facts(ctx)
    unmarked = ctx.t("doc.unmarked")
    blocks = [("h1", ctx.t("doc.title")), ("p", ctx.t("doc.living")),
              ("p", ctx.t("doc.as_of", date=ctx.today, talks=facts["talks"], changed=facts["changed"] or ctx.t("doc.never"))),
              ("h2", ctx.t("doc.criteria"))]
    if facts["live"]:
        blocks.append(("table", [ctx.t("doc.col_id"), ctx.t("doc.col_criterion"), ctx.t("doc.col_source"),
                                 ctx.t("doc.col_date"), ctx.t("doc.col_support")],
                       [[row["id"], row["text"], row["source"], row["date"], support(ctx, row)] for row in facts["live"]]))
    else:
        blocks.append(("p", ctx.t("doc.none")))
    if facts["retired"]:
        blocks += [("h2", ctx.t("doc.retired")), ("ul", ["%s: %s" % (row["id"], row["text"]) for row in facts["retired"]])]
    if facts["talks"]:
        segments = {lead["id"]: lead.get("segment") for lead in ctx.data.get("leads", [])}
        blocks += [("h2", ctx.t("doc.by_segment")),
                   ("table", [ctx.t("doc.col_segment"), ctx.t("doc.col_talks")],
                    _counted([segments.get(talk.get("lead")) for talk in talks_of(ctx)], unmarked)),
                   ("h2", ctx.t("doc.by_channel")),
                   ("table", [ctx.t("doc.col_channel"), ctx.t("doc.col_talks")],
                    _counted([ctx.name("channels", talk["channel"]) if talk.get("channel") else None
                              for talk in talks_of(ctx)], unmarked))]
    return {"blocks": blocks, "findings": ctx.check("profile", facts)}


def signs(ctx, args):
    """What every lead gave so far, by currency. Deeds are counted, words are not."""
    stages, currencies = ledger.stage_ids(ctx.shared), ctx.shared["currencies"]
    rows, found = [], []
    for lead in ctx.data.get("leads", []):
        mine = [talk for talk in talks_of(ctx) if talk.get("lead") == lead["id"]]
        seen = []
        for currency in currencies:
            dates = [talk["date"] for talk in mine if currency["id"] in talk.get("signs", [])]
            if dates:
                seen.append({"id": currency["id"], "name": currency[ctx.lang], "count": len(dates), "last": max(dates)})
        view = {"name": lead["name"], "signs": [sign["id"] for sign in seen],
                "sign_names": [kit.both(ledger.item(currencies, sign["id"])) for sign in seen],
                "before_pov": "stopped" not in lead and stages.index(lead["stage"]) < stages.index("pov")}
        found += ctx.check("signs", view)
        rows.append({"lead": lead["id"], "name": lead["name"], "stage": lead["stage"], "conversations": len(mine), "signs": seen})
    return {"leads": rows, "conversations": len(talks_of(ctx)),
            "without_a_sign": sum(1 for talk in talks_of(ctx) if not talk.get("signs")), "findings": found}


def refer(ctx):
    """What this skill refers onward: a lead that gave a sign and is not yet in a Proof of Value."""
    return referrals.from_findings(ctx.tables["refers"], signs(ctx, None)["findings"])


def channels(ctx, args):
    """The channels to the first conversations: who the people are in each, and what was done through it."""
    plans = st.get(ctx.data, "icp.plans") or []
    planned = {plan["channel"] for plan in plans}
    rows = []
    for channel in ctx.shared["channels"]:
        row = kit.localized(channel, ctx.lang)
        row.update(plans=[plan for plan in plans if plan["channel"] == channel["id"]],
                   conversations=sum(1 for talk in talks_of(ctx) if talk.get("channel") == channel["id"]),
                   leads=sum(1 for lead in ctx.data.get("leads", []) if lead["channel"] == channel["id"]))
        rows.append(row)
    summary = {"network_planned": "founders_network" in planned,
               "unplanned": [kit.both(channel) for channel in ctx.shared["channels"]
                             if channel["first"] and channel["id"] != "founders_network" and channel["id"] not in planned]}
    return {"channels": rows, "findings": ctx.check("channels", summary)}


def outreach(ctx, args):
    """The list for the coming seven days: the channel steps that are due, and the leads not yet in a conversation."""
    horizon = st.shift(ctx.today, 7)
    plans = [dict(plan, name=ctx.name("channels", plan["channel"])) for plan in st.get(ctx.data, "icp.plans") or []
             if plan.get("due") is None or plan["due"] <= horizon]
    plans.sort(key=lambda plan: (plan.get("due") or "", plan["id"]))
    leads = [{"lead": lead["id"], "name": lead["name"], "stage": ctx.name("stages", lead["stage"]),
              "next_step": lead.get("next_step")}
             for lead in ctx.data.get("leads", [])
             if ledger.is_open(lead, ctx.shared) and ledger.phase_of(ctx.shared, lead["stage"]) == "pre"]
    return {"from": ctx.today, "to": horizon, "plans": plans, "leads": leads, "findings": []}


SKILL = kit.Skill(
    name="icp-friction", prog="icp", version=__version__, package_dir=HERE, section="icp", settable=("icp.",),
    ledger_commands=("lead", "talk", "next", "log"), refer=refer,
    lists={"topics": "topics", "currencies": "currencies"},
    commands=[
        kit.Command("profile", profile, document=True),
        kit.Command("signs", signs),
        kit.Command("channels", channels),
        kit.Command("outreach", outreach),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
