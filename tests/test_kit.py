"""The shared command line, run on a small skill that exists only in this test."""

import copy
import json
import os
import shutil
import tempfile
import unittest
from decimal import Decimal

from helpers import ROOT, SHARED, call, call_json, kit, ledger, read_text, state
from pincer_engine._core import referrals

TABLES = {
    "version": 1,
    "colors": [{"id": "red", "he": "אדום", "en": "Red", "why_he": "עוצרים", "why_en": "Stop"},
               {"id": "green", "he": "ירוק", "en": "Green", "why_he": "ממשיכים", "why_en": "Go"}],
    "levels": [{"id": "low", "he": "נמוך", "en": "Low"}, {"id": "high", "he": "גבוה", "en": "High"}],
    "choices": {"demo.color": "colors"},
    "rules": {"lead": [
        {"code": "no_next", "severity": "ask", "params": {"name": "name"},
         "when": [{"path": "open", "op": "eq", "value": True}, {"path": "has_next", "op": "eq", "value": False}]},
        {"code": "late", "severity": "stop", "params": {"name": "name", "due": "next_step.due"},
         "when": [{"path": "overdue", "op": "eq", "value": True}]}]},
    "records": {
        "note": {"shape": "list", "path": "demo.notes", "prefix": "N", "stdin": "text",
                 "fields": {"text": {"required": True}, "color": {"choice": "colors"}, "weight": {"scale": [1, 5]},
                            "cost": {"number": True}}},
        "card": {"shape": "single", "path": "demo.cards.{lead}", "fields": {"title": {"required": True}, "due": {"date": True}}},
        "marks": {"shape": "map", "path": "demo.marks.{lead}", "keys": "colors", "values": "levels"}},
    "forms": {
        "review": {"shape": "list", "path": "demo.reviews", "prefix": "R", "stdin": "summary",
                   "fields": {"score": {"scale": [1, 5], "required": True}, "color": {"choice": "colors"}, "summary": {}}}},
}
STRINGS = {"version": 1, "strings": {
    "finding.no_next": {"he": "לליד {name} אין צעד הבא.", "en": "The lead {name} has no next step."},
    "finding.late": {"he": "הצעד הבא של {name} היה אמור לקרות ב-{due}.", "en": "The next step of {name} was due on {due}."},
    "finding.pick": {"he": "הצבע שנבחר: {color}. הרמות: {levels}.", "en": "The colour picked: {color}. The levels: {levels}."},
    "doc.title": {"he": "דף של {name}", "en": "A page for {name}"}}}
BANK = {"version": 1, "sides": ["profile", "depth"], "questions": [
    {"id": "Q1", "side": "profile", "level": 1, "feeds": "venture", "he": "מה המוצר?", "en": "What is the product?",
     "why_he": "כדי לדעת על מה מדברים.", "why_en": "To know what we are talking about."},
    {"id": "Q2", "side": "profile", "level": 1, "feeds": "demo.color", "he": "איזה צבע?", "en": "Which colour?",
     "why_he": "כי צריך לבחור.", "why_en": "Because one must be picked.", "set": "demo.color=red|green"},
    {"id": "Q3", "side": "depth", "level": 2, "feeds": "demo", "he": "למה אדום?", "en": "Why red?",
     "why_he": "כדי להבין.", "why_en": "To understand.", "when": [{"path": "demo.color", "op": "eq", "value": "red"}]}]}
TODAY = "2026-12-01"


def view(ctx, args):
    found = []
    for lead in ctx.data.get("leads", []):
        seen = ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today)
        found += ctx.check("scope", seen) + ctx.check("lead", seen)
    return {"findings": found, "leads": len(ctx.data.get("leads", [])), "today": ctx.today,
            "red": ctx.name("colors", "red"), "colors": ctx.rows("colors")}


def pick(ctx, args):
    return {"findings": [kit.finding("pick", "note", color=ledger.item(ctx.tables["colors"], args.color),
                                     levels=ctx.tables["levels"])]}


def paper(ctx, args):
    lead = ctx.lead(args.lead)
    blocks = [("h1", ctx.t("doc.title", name=lead["name"])), ("p", "one"), ("ul", ["a", "b"]), ("ol", ["x", "y"]),
              ("h2", "two"), ("table", ["k", "v"], [["a|b", 1], ["line\nbreak", Decimal("2.5")], ["c", "d"]]),
              ("h3", "three")]
    return {"blocks": blocks, "findings": ctx.check("lead", ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today))}


def review(ctx, args):
    text = "from the keyboard" if args.typed else None
    if args.partial:
        return {"form": ctx.form("review", args.pairs, text=text, partial=True)}
    return {"form": ctx.form("review", args.pairs, text=text)}


def bump(ctx, args):
    own = ctx.own()
    own["count"] = own.get("count", 0) + 1
    return {"count": own["count"]}


def guard(ctx, lead, stage):
    if stage == "pov":
        return [kit.finding("late", "stop", name=lead["name"], due="never")]
    if stage == "deal":
        return [kit.finding("no_next", "ask", name=lead["name"])]
    return []


def boom(ctx, args):
    raise RuntimeError("wires crossed")


def extra_check(tables, shared, strings):
    return ["the demo has no blue"] if "blue" in ledger.ids(tables["colors"]) else []


class Workspace(unittest.TestCase):
    tables, strings, bank = TABLES, STRINGS, BANK

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="kit-")
        self.addCleanup(shutil.rmtree, self.folder, True)
        scripts = os.path.join(self.folder, "skill", "scripts")
        package = os.path.join(scripts, "demo_engine")
        os.makedirs(package)
        os.makedirs(os.path.join(self.folder, "skill", "data"))
        self.write("skill/data/tables.json", json.dumps(self.tables, ensure_ascii=False))
        self.write("skill/data/shared.json", read_text(os.path.join(ROOT, "core", "shared.json")))
        self.write("skill/data/i18n.json", json.dumps(self.strings, ensure_ascii=False))
        self.write("skill/data/interview.json", json.dumps(self.bank, ensure_ascii=False))
        self.write("skill/scripts/demo.py", "import os\nimport sys\n")
        self.write("skill/scripts/demo_engine/__init__.py", "import json\nfrom demo_engine import engine\n")
        self.package = package
        self.state = os.path.join(self.folder, "venture.json")
        self.skill = self.make()

    def make(self, **changes):
        settings = dict(name="demo-skill", prog="demo", version="9.9.9", package_dir=self.package, section="demo",
                        settable=("demo.",), ledger_commands=kit.LEDGER, lists={"palette": "colors", "types": "customer_types"},
                        check=extra_check,
                        commands=[kit.Command("view", view), kit.Command("paper", paper, document=True,
                                                                         options=[(("--lead",), {"required": True})]),
                                  kit.Command("pick", pick, options=[(("--color",), {"default": "red"})]),
                                  kit.Command("review", review, options=[
                                      (("--typed",), {"action": "store_true"}), (("--partial",), {"action": "store_true"}),
                                      (("pairs",), {"nargs": "*"})]),
                                  kit.Command("bump", bump, write=True), kit.Command("boom", boom)])
        settings.update(changes)
        return kit.Skill(**settings)

    def write(self, relative, text):
        with open(os.path.join(self.folder, relative), "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_json(self, *argv, stdin=None, skill=None):
        return call_json(lambda args: kit.main(skill or self.skill, args), argv, stdin)

    def run_text(self, *argv, stdin=None):
        return call(lambda args: kit.main(self.skill, args), argv, stdin)

    def ok(self, *argv, stdin=None):
        code, payload = self.run_json(*argv, stdin=stdin)
        self.assertEqual(code, 0, payload)
        return payload

    def start(self):
        self.ok("init", "--state", self.state, "--write")
        self.ok("lead", "--state", self.state, "--write", "--today", "2026-11-01", "--add", "name=Acme",
                "customer_type=enterprise", "channel=event", "source=cold")

    def saved(self):
        return state.load(self.state)


class FrameTest(Workspace):
    def test_every_payload_says_who_answered(self):
        payload = self.ok("init")
        self.assertEqual((payload["command"], payload["skill"], payload["version"]), ("init", "demo-skill", "9.9.9"))
        self.assertEqual((payload["status"], payload["findings"], payload["written"]), ("ok", [], None))

    def test_the_commands_in_their_order(self):
        parser = kit.build_parser(self.skill, TABLES, SHARED)
        self.assertEqual(parser.command_names,
                         ["init", "interview", "answer", "set", "lead", "log", "talk", "note", "card", "marks",
                          "move", "next", "stop", "view", "paper", "pick", "review", "bump", "boom", "palette", "types",
                          "doctor"])
        self.assertEqual(parser.prog, "demo")
        self.assertIn("demo-skill engine 9.9.9", parser.description)

    def test_a_skill_takes_only_the_ledger_commands_it_asks_for(self):
        small = self.make(ledger_commands=("lead", "next"), commands=[], lists={})
        names = kit.build_parser(small, TABLES, SHARED).command_names
        self.assertEqual(names, ["init", "interview", "answer", "set", "lead", "note", "card", "marks", "next", "doctor"])
        self.assertEqual(self.run_json("move", "--lead", "L1", "--stage", "deal", skill=small)[0], 10)

    def test_where_the_data_and_the_sources_are(self):
        self.assertEqual(self.skill.data_dir, os.path.join(self.folder, "skill", "data"))
        self.assertEqual([os.path.relpath(path, self.folder) for path in self.skill.sources()],
                         [os.path.join("skill", "scripts", "demo.py"),
                          os.path.join("skill", "scripts", "demo_engine", "__init__.py")])
        self.assertEqual(self.skill.settable, ("venture.", "demo."))

    def test_usage_and_file_errors_are_ten(self):
        for argv in (["nothing"], [], ["view", "--state", os.path.join(self.folder, "missing.json")],
                     ["view", "--lang", "fr"], ["view", "--today", "tomorrow"], ["bump", "--write"],
                     ["answer", "--id", "Q9", "--text", "x"], ["answer", "--id", "Q1"]):
            code, out, err = self.run_text(*argv)
            self.assertEqual(code, 10, argv)
            self.assertEqual(out, "", argv)
        self.assertIn("demo: --write needs --state", self.run_text("bump", "--write")[2])
        self.assertIn("demo: --today is a date", self.run_text("view", "--today", "tomorrow")[2])

    def test_a_missing_or_misplaced_option_is_refused_by_the_parser(self):
        self.start()
        for argv in (["answer", "--text", "x"], ["card", "title=x"], ["marks", "red=high"],
                     ["move", "--stage", "deal"], ["move", "--lead", "L1"],
                     ["next", "--text", "call", "--due", "2026-12-09"], ["next", "--lead", "L1", "--due", "2026-12-09"],
                     ["next", "--lead", "L1", "--text", "call"],
                     ["stop", "--kind", "released", "--reason", "timing"], ["stop", "--lead", "L1", "--reason", "timing"],
                     ["stop", "--lead", "L1", "--kind", "released"], ["paper"],
                     ["interview", "--write"], ["view", "--write"], ["pick", "--write"], ["view", "--out", "x.md"],
                     ["bump", "--out", "x.md"], ["interview", "--out", "x.md"], ["doctor", "--out", "x.md"],
                     ["palette", "--state", self.state], ["doctor", "--state", self.state],
                     ["palette", "--today", TODAY], []):
            code, out, err = self.run_text(*argv)
            self.assertEqual((code, out), (10, ""), argv)
            self.assertTrue(err.startswith("usage: demo"), (argv, err))

    def test_help_is_not_an_error(self):
        code, out, _ = self.run_text("--help")
        self.assertEqual(code, 0)
        self.assertIn("doctor", out)

    def test_an_internal_fault_is_ten_never_one_or_two(self):
        code, out, err = self.run_text("boom")
        self.assertEqual((code, out), (10, ""))
        self.assertEqual(err, "demo: internal error: RuntimeError: wires crossed\n")

    def test_data_that_cannot_be_read_is_ten(self):
        self.write("skill/data/tables.json", "{not json")
        code, _, err = self.run_text("doctor")
        self.assertEqual(code, 10)
        self.assertIn("demo: the skill's data cannot be read", err)
        os.remove(os.path.join(self.folder, "skill", "data", "shared.json"))
        self.assertEqual(self.run_text("doctor")[0], 10)

    def test_a_venture_file_from_elsewhere_is_refused(self):
        self.write("venture.json", json.dumps({"schema": "other@1"}))
        code, _, err = self.run_text("view", "--state", self.state)
        self.assertEqual(code, 10)
        self.assertIn("unknown venture file schema", err)


class WriteTest(Workspace):
    def test_nothing_is_written_without_write(self):
        self.start()
        before = read_text(self.state)
        payload = self.ok("bump", "--state", self.state)
        self.assertEqual((payload["count"], payload["written"]), (1, None))
        self.ok("note", "--state", self.state, "--add", "text=x")
        self.ok("move", "--state", self.state, "--lead", "L1", "--stage", "talked")
        self.assertEqual(read_text(self.state), before)

    def test_write_saves_whole_and_leaves_no_temporary_file(self):
        self.start()
        payload = self.ok("bump", "--state", self.state, "--write")
        self.assertEqual(payload["written"], self.state)
        self.assertEqual(self.ok("bump", "--state", self.state, "--write")["count"], 2)
        self.assertEqual(self.saved()["demo"]["count"], 2)
        self.assertEqual(sorted(os.listdir(self.folder)), ["skill", "venture.json"])

    def test_init_creates_an_empty_venture_file(self):
        self.ok("init", "--state", self.state, "--write")
        self.assertEqual(self.saved(), {"schema": "bizdev-cbo/venture@1", "venture": {}, "pricing": {}})

    def test_a_command_that_only_reads_never_saves(self):
        self.start()
        payload = self.ok("pick")
        self.assertNotIn("written", payload)


class InterviewTest(Workspace):
    def test_mandatory_questions_first(self):
        code, payload = self.run_json("interview")
        self.assertEqual((code, payload["status"], payload["interview"]), (1, "ask", "ask"))
        self.assertEqual([q["id"] for q in payload["next"]], ["Q1", "Q2"])
        self.assertEqual((payload["open"], payload["open_must"], payload["answered"], payload["in_scope"]), (2, 2, 0, 2))
        first = payload["next"][1]
        self.assertEqual(first, {"id": "Q2", "side": "profile", "level": 1, "ask": "איזה צבע?", "why": "כי צריך לבחור.",
                                 "feeds": "demo.color", "set": "demo.color=red|green"})
        self.assertEqual(payload["next"][0]["set"], "")
        english = self.run_json("interview", "--lang", "en")[1]["next"][0]
        self.assertEqual((english["ask"], english["why"]), ("What is the product?", "To know what we are talking about."))

    def test_answers_arrive_verbatim_and_the_interview_moves_on(self):
        self.ok("init", "--state", self.state, "--write")
        payload = self.ok("answer", "--state", self.state, "--write", "--today", TODAY, "--id", "Q1", "--stdin",
                          stdin='  a "smart" valve = 5$\n')
        self.assertEqual(payload["recorded"], "Q1")
        self.ok("answer", "--state", self.state, "--write", "--today", TODAY, "--id", "Q2", "--skip")
        answers = self.saved()["demo"]["answers"]
        self.assertEqual(answers, {"Q1": {"text": 'a "smart" valve = 5$', "at": TODAY}, "Q2": {"skipped": True, "at": TODAY}})
        code, payload = self.run_json("interview", "--state", self.state)
        self.assertEqual((code, payload["status"], payload["interview"], payload["next"]), (0, "ok", "ready", []))
        self.ok("set", "--state", self.state, "--write", "demo.color=red")
        code, payload = self.run_json("interview", "--state", self.state)
        self.assertEqual((code, payload["interview"], [q["id"] for q in payload["next"]]), (1, "run_and_ask", ["Q3"]))
        code, payload = self.run_json("interview", "--state", self.state, "--depth", "quick")
        self.assertEqual((code, payload["interview"]), (0, "ready"))

    def test_an_answer_in_the_command_line(self):
        self.ok("init", "--state", self.state, "--write")
        self.ok("answer", "--state", self.state, "--write", "--today", TODAY, "--id", "Q1", "--text", " short ")
        self.assertEqual(self.saved()["demo"]["answers"]["Q1"]["text"], "short")


class SetTest(Workspace):
    def test_only_the_skills_own_facts_and_the_venture_profile(self):
        self.ok("init", "--state", self.state, "--write")
        payload = self.ok("set", "--state", self.state, "--write", "venture.name=Claimly", "demo.limit=14", "demo.note=a=b")
        self.assertEqual(payload["changed"], ["venture.name", "demo.limit", "demo.note"])
        saved = self.saved()
        self.assertEqual((saved["venture"]["name"], saved["demo"]["limit"], saved["demo"]["note"]), ("Claimly", 14, "a=b"))
        for pair in ("pricing.basis.unit=customer", "leads=[]", "demo.=1", "demo.limit", "schema=x"):
            code, _, err = self.run_text("set", "--state", self.state, "--write", pair)
            self.assertEqual(code, 10, pair)
            self.assertIn("only paths under venture., demo. can be set", err)
        self.assertEqual(self.saved(), saved)

    def test_fixed_choices_are_checked(self):
        self.ok("init", "--state", self.state, "--write")
        self.ok("set", "--state", self.state, "--write", "demo.color=green", "venture.customer_type=sme", "venture.stage=infra")
        for pair, allowed in (("demo.color=blue", "red, green"), ("venture.customer_type=huge", "sme, enterprise"),
                              ("venture.stage=later", "first, infra, growth")):
            code, _, err = self.run_text("set", "--state", self.state, pair)
            self.assertEqual(code, 10)
            self.assertIn("must be one of: " + allowed, err)

    def test_a_fact_is_never_overwritten_by_a_deeper_path(self):
        self.ok("init", "--state", self.state, "--write")
        self.ok("set", "--state", self.state, "--write", "demo.limit=14")
        self.assertEqual(self.run_text("set", "--state", self.state, "--write", "demo.limit.days=3")[0], 10)


class LedgerCommandsTest(Workspace):
    def test_a_lead_from_first_approach_to_stop(self):
        self.start()
        added = self.saved()["leads"][0]
        self.assertEqual((added["id"], added["stage"], added["created"]), ("L1", "listed", "2026-11-01"))
        moved = self.ok("move", "--state", self.state, "--write", "--today", "2026-11-10", "--lead", "L1", "--stage", "talked")
        self.assertEqual((moved["lead"]["stage"], moved["lead"]["phase"], moved["lead"]["days_in_stage"]), ("talked", "sale", 0))
        step = self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "send a summary", "--due", "2026-11-12")
        self.assertEqual(step["lead"]["next_step"], {"text": "send a summary", "due": "2026-11-12"})
        deal = self.ok("move", "--state", self.state, "--write", "--today", "2026-11-20", "--lead", "L1", "--stage", "deal", "--basis", "paid")
        self.assertTrue(deal["lead"]["deal_counts"])
        halted = self.ok("stop", "--state", self.state, "--write", "--today", "2026-11-25", "--lead", "L1", "--kind", "deferred",
                         "--reason", "timing", "--revisit", "2027-02-01", "--note", "new budget year")
        self.assertEqual(halted["lead"]["stopped"], {"kind": "deferred", "reason": "timing", "date": "2026-11-25",
                                                     "at_stage": "deal", "revisit": "2027-02-01", "note": "new budget year"})
        self.assertFalse(halted["lead"]["open"])
        self.assertEqual(self.saved()["leads"][0]["stopped"]["reason"], "timing")

    def test_a_skill_may_guard_a_move(self):
        self.start()
        guarded = self.make(on_move=guard)
        code, payload = self.run_json("move", "--state", self.state, "--write", "--lead", "L1", "--stage", "pov", skill=guarded)
        self.assertEqual((code, payload["status"], payload["lead"]["stage"]), (2, "stop", "listed"))
        self.assertEqual(self.saved()["leads"][0]["stage"], "listed", "a stopped move changes nothing")
        code, payload = self.run_json("move", "--state", self.state, "--write", "--lead", "L1", "--stage", "deal", "--basis", "paid",
                                      skill=guarded)
        self.assertEqual((code, payload["lead"]["stage"], [entry["code"] for entry in payload["findings"]]), (1, "deal", ["no_next"]))
        code, payload = self.run_json("move", "--state", self.state, "--write", "--lead", "L1", "--stage", "talked", skill=guarded)
        self.assertEqual((code, payload["findings"], self.saved()["leads"][0]["stage"]), (0, [], "talked"))
        self.assertEqual(self.ok("move", "--state", self.state, "--lead", "L1", "--stage", "pov")["lead"]["stage"], "pov")

    def test_refusals(self):
        self.start()
        for argv in (["move", "--lead", "L9", "--stage", "deal"], ["move", "--lead", "L1", "--stage", "won"],
                     ["next", "--lead", "L1", "--text", "call", "--due", "soon"],
                     ["stop", "--lead", "L1", "--kind", "paused", "--reason", "timing"],
                     ["lead", "--add", "name=Bolt"], ["lead", "--id", "L1", "channel=radio"],
                     ["lead", "--id", "L9", "note=x"], ["lead", "name=Bolt"], ["lead", "--add", "--id", "L1", "name=x"],
                     ["card", "title=x"], ["card", "--lead", "L9", "title=x"], ["marks", "--lead", "L1", "red=huge"]):
            code, out, err = self.run_text(argv[0], "--state", self.state, "--write", *argv[1:])
            self.assertEqual((code, out), (10, ""), argv)
        self.assertEqual(len(self.saved()["leads"]), 1)

    def test_leads_are_listed_with_what_the_rules_ask_about(self):
        self.start()
        self.ok("lead", "--state", self.state, "--write", "--id", "L1", "segment=insurers", "note=met at the fair")
        rows = self.ok("lead", "--state", self.state, "--today", "2026-11-11")["records"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["segment"], rows[0]["days_in_stage"], rows[0]["open"], rows[0]["has_next"]),
                         ("insurers", 10, True, False))
        self.assertEqual(self.ok("lead")["records"], [])

    def test_a_conversation_with_minutes_is_also_logged_as_effort(self):
        self.start()
        payload = self.ok("talk", "--state", self.state, "--write", "--today", TODAY, "--add", "lead=L1", "date=2026-11-30",
                          "with=CTO", "signs=time,resources", "minutes=45", "--stdin", stdin="They lose 20 hours a week.\n")
        self.assertEqual((payload["added"]["id"], payload["logged"]), ("C1", "A1"))
        self.assertEqual(payload["added"]["said"], "They lose 20 hours a week.")
        self.assertEqual((payload["added"]["channel"], payload["added"]["source"]), ("event", "cold"))
        saved = self.saved()
        self.assertEqual(saved["actions"], [{"id": "A1", "date": "2026-11-30", "kind": "call", "minutes": 45, "note": "C1",
                                             "lead": "L1", "stage": "listed", "phase": "pre", "created": TODAY}])
        quiet = self.ok("talk", "--state", self.state, "--write", "--add", "date=2026-11-30", "with=a founder", "minutes=0")
        self.assertEqual((quiet["added"]["id"], quiet["logged"]), ("C2", "A2"))
        self.assertNotIn("lead", self.saved()["actions"][1])
        none = self.ok("talk", "--state", self.state, "--write", "--add", "date=2026-11-30", "with=a founder")
        self.assertIsNone(none["logged"])
        self.assertEqual(len(self.saved()["actions"]), 2)

    def test_the_effort_log(self):
        self.start()
        added = self.ok("log", "--state", self.state, "--write", "--today", TODAY, "--add", "date=2026-11-30", "kind=research",
                        "lead=L1", "minutes=90", "cost=12.5", "who=dana", "--stdin", stdin="read their annual report")
        self.assertEqual(added["added"], {"id": "A1", "date": "2026-11-30", "kind": "research", "lead": "L1", "minutes": 90,
                                          "cost": 12.5, "who": "dana", "note": "read their annual report", "stage": "listed",
                                          "phase": "pre", "created": TODAY})
        self.assertEqual(len(self.ok("log", "--state", self.state)["records"]), 1)
        self.assertEqual(self.run_text("log", "--state", self.state, "--add", "date=2026-11-30", "kind=nap")[0], 10)


class RecordCommandsTest(Workspace):
    def test_a_list_of_records(self):
        self.start()
        first = self.ok("note", "--state", self.state, "--write", "--today", TODAY, "--add", "color=red", "weight=3",
                        "cost=1,200.50", "--stdin", stdin="  keep = this  ")
        self.assertEqual(first["added"], {"id": "N1", "color": "red", "weight": 3, "cost": 1200.5, "text": "keep = this",
                                          "created": TODAY})
        self.ok("note", "--state", self.state, "--write", "--add", "text=second")
        changed = self.ok("note", "--state", self.state, "--write", "--today", "2026-12-02", "--id", "N1", "color=green")
        self.assertEqual((changed["changed"]["color"], changed["changed"]["text"], changed["changed"]["updated"]),
                         ("green", "keep = this", "2026-12-02"))
        listed = self.ok("note", "--state", self.state)["records"]
        self.assertEqual([(row["id"], row["text"]) for row in listed], [("N1", "keep = this"), ("N2", "second")])
        self.assertEqual(self.saved()["demo"]["notes"][0]["color"], "green")
        self.assertEqual(self.ok("note")["records"], [])
        for argv in (["--add", "color=red"], ["--add", "text=x", "weight=9"], ["--id", "N9", "text=x"], ["text=x"]):
            self.assertEqual(self.run_text("note", "--state", self.state, *argv)[0], 10, argv)

    def test_one_record_per_lead(self):
        self.start()
        self.assertEqual(self.ok("card", "--state", self.state, "--lead", "L1")["record"], {})
        part = self.ok("card", "--state", self.state, "--write", "--today", TODAY, "--lead", "L1", "due=2026-12-09")
        self.assertEqual(part["record"], {"due": "2026-12-09", "updated": TODAY}, "one record is filled a field at a time")
        made = self.ok("card", "--state", self.state, "--write", "--today", TODAY, "--lead", "L1", "title=First")
        self.assertEqual(made["record"], {"title": "First", "due": "2026-12-09", "updated": TODAY})
        again = self.ok("card", "--state", self.state, "--write", "--today", "2026-12-03", "--lead", "L1", "title=Second")
        self.assertEqual(again["record"], {"title": "Second", "due": "2026-12-09", "updated": "2026-12-03"})
        self.assertEqual(self.saved()["demo"]["cards"], {"L1": {"title": "Second", "due": "2026-12-09", "updated": "2026-12-03"}})
        self.assertEqual(self.run_text("card", "--state", self.state, "--lead", "L1", "due=friday")[0], 10)
        self.assertEqual(self.ok("card", "--state", self.state, "--lead", "L1")["record"]["title"], "Second")

    def test_a_mapping_per_lead(self):
        self.start()
        self.assertEqual(self.ok("marks", "--state", self.state, "--lead", "L1")["record"], {})
        self.ok("marks", "--state", self.state, "--write", "--lead", "L1", "red=high")
        made = self.ok("marks", "--state", self.state, "--write", "--lead", "L1", "green=low")
        self.assertEqual(made["record"], {"red": "high", "green": "low"})
        self.assertEqual(self.saved()["demo"]["marks"], {"L1": {"red": "high", "green": "low"}})
        self.assertEqual(self.run_text("marks", "--state", self.state, "--lead", "L1", "blue=low")[0], 10)


class OutputTest(Workspace):
    def test_findings_set_the_status_and_the_exit_code(self):
        self.start()
        code, payload = self.run_json("view", "--state", self.state, "--today", TODAY)
        self.assertEqual((code, payload["status"], payload["leads"], payload["today"]), (1, "ask", 1, TODAY))
        self.assertEqual(payload["findings"], [{"code": "no_next", "severity": "ask", "params": {"name": "Acme"},
                                                "text": "לליד Acme אין צעד הבא."}])
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", "2026-11-20")
        code, payload = self.run_json("view", "--state", self.state, "--today", TODAY, "--lang", "en")
        self.assertEqual((code, payload["status"]), (2, "stop"))
        self.assertEqual(payload["findings"][0]["text"], "The next step of Acme was due on 2026-11-20.")
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", TODAY)
        self.assertEqual(self.run_json("view", "--state", self.state, "--today", TODAY)[0], 0)

    def test_the_output_is_readable_json_in_its_own_letters(self):
        self.start()
        code, out, _ = self.run_text("view", "--state", self.state, "--today", TODAY)
        self.assertTrue(out.startswith('{\n  "command": "view",\n  "skill": "demo-skill",\n'), out[:60])
        self.assertIn("לליד Acme אין צעד הבא.", out)
        self.assertTrue(out.endswith("}\n"))

    def test_a_lead_beyond_scope_is_noted_from_the_shared_rules(self):
        self.start()
        self.ok("lead", "--state", self.state, "--write", "--id", "L1", "beyond=defense")
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", TODAY)
        code, payload = self.run_json("view", "--state", self.state, "--today", TODAY, "--lang", "en")
        self.assertEqual((code, payload["status"]), (0, "ok"), "a note never stops anything")
        self.assertEqual([entry["code"] for entry in payload["findings"]], ["beyond_scope"])
        self.assertIn("The lead Acme is outside what this version covers: Defense.", payload["findings"][0]["text"])
        self.assertEqual(self.run_text("lead", "--state", self.state, "--id", "L1", "beyond=tiny")[0], 10)

    def test_a_form_checks_what_a_command_was_given(self):
        self.assertEqual(self.ok("review", "score=4", "color=red")["form"], {"score": 4, "color": "red"})
        self.assertEqual(self.ok("review", "--typed", "score=4")["form"], {"score": 4, "summary": "from the keyboard"})
        self.assertEqual(self.ok("review", "--partial", "color=green")["form"], {"color": "green"})
        for argv in (["color=red"], ["score=9"], ["score=3", "colour=red"]):
            code, _, err = self.run_text("review", *argv)
            self.assertEqual(code, 10, argv)
            self.assertTrue(err.startswith("demo: "), err)

    def test_today_defaults_to_the_real_date(self):
        self.assertEqual(self.ok("view")["today"], state.today())

    def test_tables_come_out_in_the_language_asked(self):
        payload = self.ok("view", "--lang", "en")
        self.assertEqual(payload["red"], "Red")
        self.assertEqual(payload["colors"], [{"id": "red", "text": "Red", "why": "Stop"}, {"id": "green", "text": "Green", "why": "Go"}])
        self.assertEqual(self.ok("view")["colors"][1], {"id": "green", "text": "ירוק", "why": "ממשיכים"})
        self.assertEqual(self.ok("palette")["items"][0], {"id": "red", "text": "אדום", "why": "עוצרים"})
        self.assertEqual(self.ok("types", "--lang", "en")["items"][0], {"id": "sme", "text": "Small customer, SMB"})

    def test_table_rows_in_a_finding_are_rendered_in_the_language_asked(self):
        hebrew = self.ok("pick", "--color", "green")["findings"][0]
        self.assertEqual(hebrew["text"], "הצבע שנבחר: ירוק. הרמות: נמוך, גבוה.")
        self.assertEqual(hebrew["params"], {"color": "ירוק", "levels": "נמוך, גבוה"})
        english = self.ok("pick", "--lang", "en")["findings"][0]
        self.assertEqual(english["text"], "The colour picked: Red. The levels: Low, High.")

    def test_parameters_that_are_not_table_rows_stay_as_they_are(self):
        found = [kit.finding("x", "note", word="the end", raw={"he": "רק עברית"}, plain={"a": 1}, count=3,
                             rows=[{"he": "א", "en": "A"}, "b"])]
        self.assertEqual(kit.localize(found, "en")[0]["params"],
                         {"word": "the end", "raw": {"he": "רק עברית"}, "plain": {"a": 1}, "count": 3, "rows": "A, b"})
        self.assertEqual(found[0]["params"]["rows"], [{"he": "א", "en": "A"}, "b"], "the finding itself is not changed")

    def test_a_rows_text_in_both_languages(self):
        row = TABLES["colors"][0]
        self.assertEqual(kit.both(row), {"he": "אדום", "en": "Red"})
        self.assertEqual(kit.both(row, "why"), {"he": "עוצרים", "en": "Stop"})

    def test_a_rows_line_sits_inside_a_sentence(self):
        row = {"id": "g1", "he": "אלוף בדרגה 5.", "en": "Champion at level 5.", "why_he": "כי.", "why_en": "Because."}
        self.assertEqual(kit.line(row), {"he": "אלוף בדרגה 5", "en": "Champion at level 5"})
        self.assertEqual(kit.line({"he": "מי חותם?", "en": "Who signs?"}), {"he": "מי חותם?", "en": "Who signs?"})

    def test_numbers_come_out_as_numbers(self):
        self.assertEqual(kit.jsonable({"a": Decimal("2.50"), "b": [Decimal("3"), (Decimal("0.12345"),)], "c": "x", "d": None}),
                         {"a": 2.5, "b": [3, [0.1235]], "c": "x", "d": None})

    def test_a_document_goes_to_the_screen_or_to_a_file(self):
        self.start()
        code, out, _ = self.run_text("paper", "--state", self.state, "--lead", "L1", "--lang", "en", "--today", TODAY)
        self.assertEqual(code, 1, "the lead has no next step, and the exit code says so")
        self.assertEqual(out, "# A page for Acme\n\none\n\n- a\n- b\n\n1. x\n2. y\n\n## two\n\n| k | v |\n| --- | --- |\n"
                              "| a/b | 1 |\n| line break | 2.5 |\n| c | d |\n\n### three\n")
        target = os.path.join(self.folder, "out", "page.md")
        code, payload = self.run_json("paper", "--state", self.state, "--lead", "L1", "--out", target, "--today", TODAY)
        self.assertEqual((code, payload["out"], payload["status"]), (1, target, "ask"))
        self.assertNotIn("blocks", payload)
        self.assertNotIn("written", payload)
        self.assertTrue(read_text(target).startswith("# דף של Acme\n"))
        again = os.path.join(self.folder, "out", "second.md")
        self.assertEqual(self.run_json("paper", "--state", self.state, "--lead", "L1", "--out", again, "--today", TODAY)[0], 1)
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, "out"))), ["page.md", "second.md"])
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", TODAY)
        self.assertEqual(self.run_text("paper", "--state", self.state, "--lead", "L1", "--today", TODAY)[0], 0)

    def test_an_unknown_block_is_a_fault(self):
        with self.assertRaises(ValueError):
            kit.markdown([("h9", "x")])
        self.assertEqual(kit.markdown([("p", "only")]), "only\n")


class DoctorTest(Workspace):
    def test_doctor_measures_what_it_reports(self):
        payload = self.ok("doctor")
        self.assertEqual((payload["questions"], payload["strings"], payload["commands"]), (3, 6, 22))
        self.assertEqual(payload["imports"], ["json", "os", "sys"])
        self.assertEqual((payload["network"], payload["subprocess"], payload["environment"], payload["dynamic_code"]),
                         (False, False, False, []))
        self.assertEqual((payload["problems"], payload["severities"]), ([], ["note", "ask", "stop"]))

    def test_doctor_notices_what_the_source_does(self):
        cases = {"import socket\n": ("network", "unexpected import: socket"),
                 "import subprocess\n": ("subprocess", "unexpected import: subprocess"),
                 "import os\nos.system('x')\n": ("subprocess", "unexpected call: os.system"),
                 "import os\nos.environ.get('X')\n": ("environment", "unexpected call: os.environ"),
                 "import os\nos.getenv('X')\n": ("environment", "unexpected call: os.getenv"),
                 "from urllib import request\n": ("network", "unexpected import: urllib")}
        for source, (flag, problem) in cases.items():
            self.write("skill/scripts/demo_engine/extra.py", source)
            code, payload = self.run_json("doctor")
            self.assertEqual(code, 2, source)
            raised = [name for name in ("network", "subprocess", "environment") if payload[name]]
            self.assertEqual(raised, [flag], source)
            self.assertEqual(payload["problems"], [problem])
            self.assertEqual(payload["findings"][0]["text"], "הבדיקה העצמית נכשלה: %s" % problem)
        self.write("skill/scripts/demo_engine/extra.py", "import os\nx = eval('1')\nos.path.join('a')\nos.makedirs\n")
        code, payload = self.run_json("doctor")
        self.assertEqual((payload["dynamic_code"], payload["problems"]), (["eval"], ["unexpected call: eval"]))
        self.assertEqual((payload["subprocess"], payload["environment"], payload["network"]), (False, False, False))

    def test_the_entry_script_is_inspected_too(self):
        self.write("skill/scripts/demo.py", "import http.client\n")
        code, payload = self.run_json("doctor")
        self.assertEqual((code, payload["network"]), (2, True))

    def test_relative_imports_and_the_engines_own_name_are_not_counted(self):
        self.write("skill/scripts/demo_engine/extra.py", "from . import other\nfrom .other import thing\nimport demo_engine.x\n")
        self.assertEqual(self.ok("doctor")["imports"], ["json", "os", "sys"])


class DataCheckTest(unittest.TestCase):
    def problems(self, tables=None, shared=None, bank=None, strings=None, **settings):
        made = dict(name="demo-skill", prog="demo", version="1", package_dir=os.path.join("x", "scripts", "demo_engine"),
                    section="demo", settable=("demo.",), lists={"palette": "colors"}, check=extra_check)
        made.update(settings)
        if strings is None:
            strings = dict((shared or SHARED)["strings"], **STRINGS["strings"])
        return kit.check_data(kit.Skill(**made), tables or TABLES, shared or SHARED,
                              BANK["questions"] if bank is None else bank, strings)

    def change(self, source, edit):
        changed = copy.deepcopy(source)
        edit(changed)
        return changed

    def test_sound_data_has_no_problems(self):
        self.assertEqual(self.problems(), [])
        self.assertEqual(self.problems(bank=[], lists={}, check=None), [])

    def test_questions(self):
        twice = BANK["questions"] + [BANK["questions"][0]]
        self.assertEqual(self.problems(bank=twice), ["question Q1 appears twice"])
        for key in ("side", "feeds", "he", "en", "why_he", "why_en"):
            bank = self.change(BANK["questions"], lambda questions: questions[0].update({key: ""}))
            self.assertEqual(self.problems(bank=bank), ["question Q1 has no %s" % key])
        bank = self.change(BANK["questions"], lambda questions: questions[0].update(level=4))
        self.assertEqual(self.problems(bank=bank), ["question Q1 has an unknown level"])
        bank = self.change(BANK["questions"], lambda questions: questions[0].pop("level"))
        self.assertEqual(self.problems(bank=bank), ["question Q1 has no level", "question Q1 has an unknown level"])
        for when in ([{"path": "a", "op": "like"}], [{"op": "exists"}]):
            bank = self.change(BANK["questions"], lambda questions: questions[2].update(when=when))
            self.assertEqual(self.problems(bank=bank), ["question Q3 has a broken condition"])
        for hint in ("pricing.basis.unit=customer", "demo.color"):
            bank = self.change(BANK["questions"], lambda questions: questions[1].update(set=hint))
            self.assertEqual(self.problems(bank=bank), ["question Q2 has a set hint outside what can be set"])
        bank = self.change(BANK["questions"], lambda questions: questions[1].update(set="venture.name=x demo.a=1"))
        self.assertEqual(self.problems(bank=bank), [])
        self.assertEqual(self.problems(bank=[{"level": 1}])[0], "question ? has no side")

    def test_strings(self):
        every = dict(SHARED["strings"], **STRINGS["strings"])
        for lang in ("he", "en"):
            strings = self.change(every, lambda table: table["doc.title"].update({lang: ""}))
            self.assertEqual(self.problems(strings=strings), ["string doc.title is missing a language"])
        strings = self.change(every, lambda table: table["doc.title"].update(en="A page for {who}"))
        self.assertEqual(self.problems(strings=strings), ["string doc.title has different placeholders in Hebrew and English"])

    def test_every_text_in_a_table_is_in_both_languages(self):
        tables = self.change(TABLES, lambda made: made["colors"][1].update(en=""))
        self.assertEqual(self.problems(tables=tables), ["tables.colors.green has a text that is not in both languages"])
        tables = self.change(TABLES, lambda made: made["colors"][0].pop("why_en"))
        self.assertEqual(self.problems(tables=tables), ["tables.colors.red has a text that is not in both languages"])
        tables = self.change(TABLES, lambda made: made["colors"][0].update(why_he=""))
        self.assertEqual(self.problems(tables=tables), ["tables.colors.red has a text that is not in both languages"])
        tables = self.change(TABLES, lambda made: made.update(deep={"a": [["x"], {"he": "כן"}]}))
        self.assertEqual(self.problems(tables=tables), ["tables.deep.a.1 has a text that is not in both languages"])
        shared = self.change(SHARED, lambda made: made["sources"][0].update(en=""))
        self.assertEqual(self.problems(shared=shared), ["shared.sources.warm has a text that is not in both languages"])

    def test_a_table_lives_in_one_place(self):
        tables = self.change(TABLES, lambda made: made.update(stages=[], sources=[]))
        self.assertEqual(self.problems(tables=tables), ["table sources is in the skill and in the shared tables",
                                                        "table stages is in the skill and in the shared tables"])

    def test_rules(self):
        tables = self.change(TABLES, lambda made: made["rules"]["lead"][0].update(severity="loud"))
        self.assertEqual(self.problems(tables=tables), ["rule no_next in lead has an unknown severity"])
        tables = self.change(TABLES, lambda made: made["rules"]["lead"].append({"code": "silent", "severity": "note"}))
        self.assertEqual(self.problems(tables=tables), ["rule silent in lead has no text"])
        tables = self.change(TABLES, lambda made: made["rules"].update(other={"code": "x"}))
        self.assertEqual(self.problems(tables=tables), ["rule table other is not a list"])
        shared = self.change(SHARED, lambda made: made["rules"]["scope"].append({"code": "quiet", "severity": "loud"}))
        self.assertEqual(self.problems(shared=shared), ["rule quiet in scope has an unknown severity",
                                                        "rule quiet in scope has no text"])
        own = self.change(TABLES, lambda made: made["rules"].update(scope=[{"code": "no_next", "severity": "ask"}]))
        self.assertEqual(self.problems(tables=own), [], "a skill may put its own table in place of a shared one")

    def test_records_lists_and_choices(self):
        tables = self.change(TABLES, lambda made: made["records"]["note"].pop("prefix"))
        self.assertEqual(self.problems(tables=tables), ["record note in the skill's tables has no id prefix"])
        shared = self.change(SHARED, lambda made: made["records"]["lead"].pop("prefix"))
        self.assertEqual(self.problems(shared=shared), ["record lead in the shared tables has no id prefix"])
        tables = self.change(TABLES, lambda made: made["forms"]["review"].pop("prefix"))
        self.assertEqual(self.problems(tables=tables), ["record review in the skill's forms has no id prefix"])
        self.assertEqual(self.problems(lists={"palette": "colors", "b": "nothing", "a": "void"}),
                         ["command a lists a table that does not exist: void", "command b lists a table that does not exist: nothing"])
        tables = self.change(TABLES, lambda made: made["choices"].update({"demo.size": "sizes"}))
        self.assertEqual(self.problems(tables=tables), ["demo.size takes its values from a table that does not exist: sizes"])
        shared = self.change(SHARED, lambda made: made["choices"].update({"venture.stage": "nothing"}))
        self.assertEqual(self.problems(shared=shared), ["venture.stage takes its values from a table that does not exist: nothing"])

    def test_a_skill_adds_its_own_check(self):
        tables = self.change(TABLES, lambda made: made["colors"].append({"id": "blue", "he": "כחול", "en": "Blue"}))
        self.assertEqual(self.problems(tables=tables), ["the demo has no blue"])
        self.assertEqual(self.problems(tables=tables, check=None), [])


def refer(ctx):
    found = []
    for lead in ctx.data.get("leads", []):
        found += ctx.check("lead", ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today))
    return referrals.from_findings(ctx.tables["refers"], found)


class ReferTest(Workspace):
    """A skill that says what it refers onward: the venture file follows after every command that writes."""

    tables = dict(TABLES, refers=[{"code": "no_next", "about": "name"}])
    ACME = [{"code": "no_next", "about": "Acme"}]

    def setUp(self):
        super().setUp()
        self.skill = self.make(refer=refer)
        self.start()

    def kept(self):
        return self.saved().get("referrals")

    def test_every_command_that_writes_records_what_the_skill_refers_onward(self):
        self.assertEqual(self.kept(), {"demo-skill": {"at": "2026-11-01", "items": self.ACME, "since": []}})
        steps = [("answer", "--id", "Q1", "--text", "x"), ("set", "demo.color=red"), ("note", "--add", "text=x"),
                 ("move", "--lead", "L1", "--stage", "talked"), ("bump",)]
        for day, argv in enumerate(steps, 2):
            today = "2026-11-%02d" % day
            self.ok(*argv, "--state", self.state, "--write", "--today", today)
            self.assertEqual(self.kept(), {"demo-skill": {"at": today, "items": self.ACME, "since": []}}, argv)

    def test_a_referral_goes_when_what_raised_it_is_gone(self):
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", "2026-12-10")
        self.assertNotIn("referrals", self.saved())
        self.assertEqual(sorted(self.saved()), ["leads", "pricing", "schema", "venture"])

    def test_reading_and_running_without_write_record_nothing(self):
        before = read_text(self.state)
        self.ok("next", "--state", self.state, "--lead", "L1", "--text", "call", "--due", "2026-12-10")
        self.assertEqual(self.run_json("view", "--state", self.state)[0], 1)
        self.ok("pick")
        self.assertEqual(read_text(self.state), before)

    def test_a_new_venture_file_holds_no_referrals(self):
        fresh = os.path.join(self.folder, "fresh.json")
        self.ok("init", "--state", fresh, "--write")
        self.assertEqual(state.load(fresh), {"schema": "bizdev-cbo/venture@1", "venture": {}, "pricing": {}})

    def test_a_write_leaves_what_others_referred_and_notes_the_visit(self):
        data = self.saved()
        data["referrals"]["other-skill"] = {"at": "2026-10-01", "items": [{"code": "x"}], "since": []}
        state.save(self.state, data)
        self.ok("bump", "--state", self.state, "--write", "--today", "2026-11-05")
        self.assertEqual(self.kept(), {"demo-skill": {"at": "2026-11-05", "items": self.ACME, "since": []},
                                       "other-skill": {"at": "2026-10-01", "items": [{"code": "x"}], "since": ["demo-skill"]}})
        self.ok("next", "--state", self.state, "--write", "--lead", "L1", "--text", "call", "--due", "2026-12-10")
        self.assertEqual(self.kept(), {"other-skill": {"at": "2026-10-01", "items": [{"code": "x"}], "since": ["demo-skill"]}})

    def test_a_skill_that_refers_nothing_still_notes_its_visit(self):
        """Every skill that writes is a visit, also one with no refers table of its own."""
        quiet = self.make(name="quiet-skill")
        code, payload = self.run_json("bump", "--state", self.state, "--write", skill=quiet)
        self.assertEqual((code, payload["count"]), (0, 1))
        self.assertEqual(self.kept(), {"demo-skill": {"at": "2026-11-01", "items": self.ACME, "since": ["quiet-skill"]}})
        self.assertEqual(self.run_json("bump", "--state", self.state, skill=quiet)[0], 0)
        self.assertEqual(self.run_json("bump", "--state", self.state, "--write", skill=self.make(name="third-skill"))[0], 0)
        self.assertEqual(self.kept()["demo-skill"]["since"], ["quiet-skill", "third-skill"])

    def test_a_skill_no_referral_points_to_leaves_no_trace_of_its_visit(self):
        aside = self.make(name="aside-skill", visits=False)
        before = self.kept()
        code, payload = self.run_json("bump", "--state", self.state, "--write", skill=aside)
        self.assertEqual((code, payload["count"], payload["written"]), (0, 1, self.state))
        self.assertEqual(self.kept(), before)
        self.assertEqual(self.saved()["demo"]["count"], 1)

    def test_a_venture_file_with_broken_referrals_is_refused(self):
        data = self.saved()
        data["referrals"] = ["x"]
        with open(self.state, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(data))
        code, out, err = self.run_text("view", "--state", self.state)
        self.assertEqual((code, out, err), (10, "", "demo: 'referrals' must be an object\n"))


class ReferDataTest(DataCheckTest):
    BOTH = "a skill refers onward with a refers table and a refer function, both or neither"

    def test_what_a_skill_refers_onward_is_a_finding_of_its_own(self):
        refers = self.change(TABLES, lambda tables: tables.update(refers=[{"code": "no_next", "about": "name"}]))
        self.assertEqual(self.problems(tables=refers, refer=refer), [])
        self.assertEqual(self.problems(tables=refers), [self.BOTH])
        self.assertEqual(self.problems(refer=refer), [self.BOTH])
        unknown = self.change(refers, lambda tables: tables["refers"].append({"code": "nowhere"}))
        self.assertEqual(self.problems(tables=unknown, refer=refer), ["the refers table names a finding no rule raises: nowhere"])
        empty = self.change(TABLES, lambda tables: tables.update(refers=[]))
        self.assertEqual(self.problems(tables=empty), [])
        self.assertEqual(self.problems(tables=refers, refer=refer, visits=False), ["a skill that refers onward also records its visits"])
        self.assertEqual(self.problems(visits=False), [])


if __name__ == "__main__":
    unittest.main()
