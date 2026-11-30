"""The Advisory Board: which kind of advisor answers the venture's most pressing need, and on what terms.

The engine maps the core need to one of the guide's three kinds of advisor,
keeps the list of advisors with what each contributes and what is expected of
each, and checks the guide's three mistakes: big names with little
contribution, expectations nobody defined, and a board too big too soon. The
guide's numbers for hours and equity are shown as a reference point. Whom to
choose and what to pay stay with the founder.
"""

import os

from . import __version__
from ._core import kit, ledger, state as st
from ._core.money import ZERO

HERE = os.path.dirname(os.path.abspath(__file__))
AGREED = ("contribution", "expectations", "rhythm", "hours", "equity", "vesting_years")
ON_LIST = ("candidate", "approached", "engaged")


def advisors_of(ctx):
    return st.get(ctx.data, "advisory.advisors") or []


def need_view(ctx):
    """The core need, with the kind of advisor it leads to once the founder named it."""
    need = dict(st.get(ctx.data, "advisory.need") or {}, ref=ctx.tables["reference"])
    if need.get("core"):
        row = ledger.item(ctx.tables["needs"], need["core"])
        kind = ledger.item(ctx.tables["engines"], row["archetype"])
        need.update(archetype=kind["id"], need_name=kit.both(row), archetype_name=kit.both(kind), profile=kit.both(kind, "profile"))
    return need


def advisor_view(ctx, advisor):
    """An advisor with the facts the rules ask about."""
    return dict(advisor, ref=ctx.tables["reference"], checked=advisor.get("validated", ZERO),
                days_since_update=st.days_between(advisor.get("last_update"), ctx.today))


def match(ctx, args):
    """The kind of advisor the core need leads to, and what to look for in one."""
    need = need_view(ctx)
    kind = kit.localized(ledger.item(ctx.tables["engines"], need["archetype"]), ctx.lang) if "archetype" in need else None
    return {"need": need["need_name"][ctx.lang] if kind else None, "archetype": kind,
            "funnel_ends": ctx.rows("funnel_ends") if need.get("core") == "breakthrough" else [],
            "findings": ctx.check("need", need)}


def board(ctx, args):
    """The board as a whole: who is on the list and in which state, and the flags on each advisor."""
    need, advisors = need_view(ctx), advisors_of(ctx)
    listed = [advisor for advisor in advisors if advisor.get("status", "candidate") in ON_LIST]
    summary = dict(need, engaged=sum(1 for advisor in advisors if advisor.get("status") == "engaged"),
                   covered=any(advisor.get("archetype") == need.get("archetype") for advisor in listed))
    found = ctx.check("board", summary)
    for advisor in listed:
        found += ctx.check("advisor", advisor_view(ctx, advisor))
    rows = [{"id": advisor["id"], "name": advisor["name"], "status": ctx.name("statuses", advisor.get("status", "candidate")),
             "archetype": ledger.item(ctx.tables["engines"], advisor["archetype"])["short"] if advisor.get("archetype") else None,
             "hours": advisor.get("hours"), "equity": advisor.get("equity")} for advisor in advisors]
    return {"advisors": rows, "engaged": summary["engaged"], "reference": ctx.tables["reference"], "findings": found}


def profile(ctx, args):
    """The advisor the venture looks for and the frame of the engagement. With an advisor, what was agreed with them."""
    need, lang, unset = need_view(ctx), ctx.lang, ctx.t("doc.unset")
    advisor = ledger.find(advisors_of(ctx), args.advisor) if args.advisor else None
    title = ctx.t("doc.advisor_title", name=advisor["name"]) if advisor else ctx.t("doc.sought_title")
    kind_id = advisor.get("archetype") if advisor else need.get("archetype")
    blocks = [("h1", title), ("p", ctx.t("doc.need_line", need=need["need_name"][lang] if "need_name" in need else unset))]
    if kind_id:
        kind = kit.localized(ledger.item(ctx.tables["engines"], kind_id), lang)
        blocks += [("h2", ctx.t("doc.archetype", name=kind["text"])), ("p", kind["profile"])]
        if "validate" in kind:
            blocks.append(("p", kind["validate"]))
        blocks += [("h2", ctx.t("doc.gives")),
                   ("ul", [ctx.t("doc.need_text", text=kind["need"]), ctx.t("doc.value_text", text=kind["value"])])]
    blocks += [("h2", ctx.t("doc.frame")),
               ("ul", [ctx.t("doc.frame_line", name=row["text"], text=row["how"]) for row in ctx.rows("structure")]),
               ("p", ctx.t("doc.reference_note"))]
    found = ctx.check("need", need)
    if advisor:
        shown = dict(advisor, expectations=", ".join(advisor.get("expectations", [])))
        if advisor.get("rhythm"):
            shown["rhythm"] = ctx.name("rhythms", advisor["rhythm"])
        blocks += [("h2", ctx.t("doc.agreed", name=advisor["name"])),
                   ("ul", [ctx.t("doc.line_" + name, value=unset if shown.get(name) in (None, "") else shown[name])
                           for name in AGREED])]
        found = ctx.check("advisor", advisor_view(ctx, advisor))
    blocks += [("h2", ctx.t("doc.mistakes")), ("ul", [row["text"] for row in ctx.rows("mistakes")])]
    return {"blocks": blocks, "findings": found}


SKILL = kit.Skill(
    name="advisory-board", prog="advisory", version=__version__, package_dir=HERE, section="advisory",
    settable=("advisory.",), ledger_commands=("log",),
    lists={"engines": "engines", "structure": "structure", "mistakes": "mistakes", "tools": "tools"},
    commands=[
        kit.Command("match", match),
        kit.Command("board", board),
        kit.Command("profile", profile, options=[(("--advisor",), {})], document=True),
    ])


def main(argv=None):
    return kit.main(SKILL, argv)
