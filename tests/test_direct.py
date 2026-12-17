"""direct-sales: the state of every lead, the checks of the direct process, the week, the effort and the cookie cutter."""

import os
import unittest

from helpers import SkillWorkspace, codes, read_json, skill_folder, state


class DirectCase(SkillWorkspace):
    SKILL, PACKAGE = "direct-sales", "direct_engine"

    def move(self, lead, stage, today, basis=None):
        argv = ["move", "--write", "--today", today, "--lead", lead, "--stage", stage] + (["--basis", basis] if basis else [])
        return self.run_json(*argv)

    def step(self, lead, due, text="call"):
        self.ok("next", "--write", "--lead", lead, "--text", text, "--due", due)

    def log(self, *pairs):
        return self.ok("log", "--write", "--add", *pairs)

    def proof(self, lead, *pairs):
        return self.ok("proof", "--lead", lead, "--write", *pairs)

    def pipeline(self, lang="he", today=None):
        argv = ["pipeline", "--lang", lang] + (["--today", today] if today else [])
        return self.run_json(*argv)

    def found(self, lang="he", today=None):
        return self.pipeline(lang, today)[1]["findings"]

    def settle(self, lead, due="2026-12-05"):
        """A lead nothing is asked about: it has a step, and the founder's limit is set."""
        self.step(lead, due)
        self.ok("set", "--write", "sales.stage_days=30")


class PipelineTest(DirectCase):
    def test_an_empty_pipeline_asks_nothing(self):
        code, payload = self.pipeline()
        self.assertEqual((code, payload["findings"], payload["open"], payload["stopped"], payload["limit"]), (0, [], 0, [], None))
        self.assertEqual([stage["id"] for stage in payload["stages"]],
                         ["listed", "contacted", "replied", "talked", "qualified", "pov", "deal", "onboarded"])
        self.assertTrue(all(stage["leads"] == [] for stage in payload["stages"]))

    def test_leads_are_shown_at_their_stage(self):
        one, two, three = self.add_lead(), self.add_lead("Bolt", "sme"), self.add_lead("Core", "sme")
        self.move(one, "talked", "2026-11-21")
        self.step(one, "2026-12-05", "Send the summary")
        self.ok("stop", "--write", "--lead", three, "--kind", "deferred", "--reason", "timing", "--revisit", "2027-03-01")
        payload = self.pipeline("en")[1]
        stages = {stage["id"]: stage for stage in payload["stages"]}
        self.assertEqual((stages["talked"]["name"], stages["talked"]["phase"]), ("Conversation held", "The sale"))
        self.assertEqual(stages["talked"]["leads"], [{"id": one, "name": "Acme", "days_in_stage": 10,
                                                      "next_step": {"text": "Send the summary", "due": "2026-12-05"},
                                                      "overdue": False, "signs": []}])
        self.assertEqual([row["name"] for row in stages["listed"]["leads"]], ["Bolt"])
        self.assertEqual(payload["open"], 2)
        self.assertEqual([(row["name"], row["stopped"]["reason"]) for row in payload["stopped"]], [("Core", "timing")])

    def test_an_open_lead_needs_a_next_step_with_a_date(self):
        lead = self.add_lead()
        self.ok("set", "--write", "sales.stage_days=60")
        code, payload = self.pipeline("en")
        self.assertEqual((code, codes(payload["findings"])), (1, ["lead_no_next"]))
        self.assertEqual(payload["findings"][0]["text"], "The lead Acme has no next step with a date. What is the next step, and when?")
        self.step(lead, self.TODAY)
        self.assertEqual(self.pipeline()[0], 0, "due today is not overdue")
        code, payload = self.pipeline("en", "2026-12-02")
        self.assertEqual(codes(payload["findings"]), ["lead_overdue"])
        self.assertEqual(payload["findings"][0]["text"], "The next step with Acme was due on 2026-12-01: call. Did it happen?")

    def test_a_stopped_lead_and_a_customer_are_not_asked_for_a_step(self):
        one, two = self.add_lead(), self.add_lead("Bolt", "sme")
        self.ok("set", "--write", "sales.stage_days=400")
        self.ok("stop", "--write", "--lead", one, "--kind", "released", "--reason", "product")
        self.move(two, "deal", "2026-11-20", "paid")
        self.move(two, "onboarded", "2026-11-25")
        self.assertEqual(self.pipeline()[1]["findings"], [])

    def test_the_founders_own_number_of_days_in_a_stage(self):
        lead = self.add_lead(today="2026-11-01")
        self.step(lead, "2026-12-05")
        code, payload = self.pipeline("en")
        self.assertEqual(codes(payload["findings"]), ["no_stage_limit"])
        self.assertEqual(payload["findings"][0]["severity"], "ask")
        self.ok("set", "--write", "sales.stage_days=30")
        self.assertEqual(self.pipeline()[1]["findings"], [], "thirty days in the stage is not more than thirty")
        self.ok("set", "--write", "sales.stage_days=29")
        code, payload = self.pipeline("en")
        self.assertEqual((code, payload["limit"], codes(payload["findings"])), (1, 29, ["lead_stuck"]))
        self.assertEqual(payload["findings"][0]["text"], 'The lead Acme has been 30 days at the stage "Lead on the list", '
                                                         "more than the 29 days you set. Go on, release or defer?")
        self.assertIn('בשלב "ליד ברשימה"', self.found()[0]["text"])

    def test_a_number_that_is_not_a_number_of_days_is_no_limit(self):
        lead = self.add_lead()
        self.step(lead, "2026-12-05")
        for value in ("two weeks", "0", "-5"):
            self.ok("set", "--write", "sales.stage_days=" + value)
            self.assertEqual(codes(self.found()), ["no_stage_limit"], value)

    def test_a_pitch_before_discovery_is_a_note(self):
        lead = self.add_lead()
        self.settle(lead)
        self.log("date=2026-11-10", "kind=pitch", "lead=" + lead, "minutes=30")
        code, payload = self.pipeline("en")
        self.assertEqual((code, codes(payload["findings"], "note")), (0, ["pitch_before_discovery"]))
        self.log("date=2026-11-12", "kind=discovery", "lead=" + lead, "minutes=30")
        self.assertEqual(codes(self.found()), ["pitch_before_discovery"], "the pitch still came first")
        self.log("date=2026-11-10", "kind=discovery", "lead=" + lead, "minutes=30")
        self.assertEqual(self.found(), [], "the same day is not before")

    def test_discovery_alone_or_another_leads_pitch_raises_nothing(self):
        one, two = self.add_lead(), self.add_lead("Bolt", "sme")
        self.settle(one)
        self.step(two, "2026-12-05")
        self.log("date=2026-11-10", "kind=discovery", "lead=" + one, "minutes=30")
        self.assertEqual(self.found(), [])
        self.log("date=2026-11-08", "kind=pitch", "lead=" + two, "minutes=30")
        found = self.found("en")
        self.assertEqual(codes(found), ["pitch_before_discovery"])
        self.assertIn("With Bolt a solution pitch", found[0]["text"])

    def test_a_pipeline_that_rests_on_one_lead(self):
        one, two = self.add_lead(), self.add_lead("Bolt", "sme")
        self.settle(one)
        self.step(two, "2026-12-05")
        self.assertEqual(self.found(), [], "nobody is in the sale yet")
        self.move(one, "talked", "2026-11-30")
        found = self.found("en")
        self.assertEqual((codes(found), found[0]["severity"]), (["one_customer"], "note"))
        self.assertEqual(found[0]["text"], "The pipeline rests at the moment on one lead in the sale: Acme.")
        self.move(two, "qualified", "2026-11-30")
        self.assertEqual(self.found(), [])
        self.ok("stop", "--write", "--lead", two, "--kind", "released", "--reason", "budget")
        self.assertEqual(codes(self.found()), ["one_customer"], "a stopped lead does not carry the pipeline")

    def test_actions_logged_with_no_duration(self):
        lead = self.add_lead()
        self.settle(lead)
        self.log("date=2026-11-10", "kind=research", "lead=" + lead)
        self.log("date=2026-11-11", "kind=outreach")
        self.log("date=2026-11-12", "kind=call", "lead=" + lead, "minutes=0")
        code, payload = self.pipeline("en")
        self.assertEqual((code, codes(payload["findings"])), (1, ["actions_without_effort"]))
        self.assertEqual(payload["findings"][0]["text"], "Actions logged with no duration: 2. How long did each take?")

    def test_a_lead_beyond_scope_is_noted(self):
        lead = self.add_lead()
        self.settle(lead)
        self.ok("lead", "--write", "--id", lead, "beyond=large")
        self.assertEqual(codes(self.found()), ["beyond_scope"])


class ProofOfValueTest(DirectCase):
    def test_a_lead_does_not_enter_a_proof_of_value_without_a_measure_and_an_end(self):
        lead = self.add_lead()
        for pairs in ((), ("kpi=Triage in 4 hours",), ("kpi=", "end=2027-02-15")):
            if pairs:
                self.proof(lead, *pairs)
            code, payload = self.move(lead, "pov", "2026-11-30")
            self.assertEqual((code, payload["status"], codes(payload["findings"])), (2, "stop", ["pov_needs_measure_and_end"]), pairs)
            self.assertEqual(self.saved()["leads"][0]["stage"], "listed")
        self.proof(lead, "kpi=Triage in 4 hours")
        code, payload = self.move(lead, "pov", "2026-11-30")
        self.assertEqual((code, payload["lead"]["stage"], payload["findings"]), (0, "pov", []))
        self.assertEqual(self.saved()["leads"][0]["stage"], "pov")

    def test_other_moves_are_not_guarded(self):
        lead = self.add_lead()
        for stage in ("contacted", "talked", "qualified"):
            self.assertEqual(self.move(lead, stage, "2026-11-30")[0], 0)
        self.assertEqual(self.move(lead, "deal", "2026-11-30", "signed")[0], 0)

    def test_a_proof_of_value_that_was_opened_elsewhere_is_asked_about(self):
        lead = self.add_lead()
        self.settle(lead)
        data = self.saved()
        data["leads"][0]["stage"] = "pov"
        data["leads"][0]["history"].append({"stage": "pov", "date": "2026-11-30"})
        state.save(self.state, data)
        self.assertEqual(codes(self.found(), "ask"), ["pov_without_measure", "pov_without_end", "pov_without_consideration"])
        self.proof(lead, "kpi=Triage in 4 hours")
        self.assertEqual(codes(self.found(), "ask"), ["pov_without_end", "pov_without_consideration"])
        self.proof(lead, "end=2027-02-15", "consideration=paid")
        self.assertEqual(codes(self.found(), "ask"), [])

    def test_free_or_symbolic_needs_the_conditions_set_in_pricing(self):
        lead = self.add_lead()
        self.settle(lead)
        for kind in ("free", "symbolic"):
            self.proof(lead, "kpi=Triage in 4 hours", "end=2027-02-15", "consideration=" + kind, "returns=")
            found = self.found("en")
            self.assertEqual(codes(found), ["free_no_return", "free_not_recorded"], kind)
            self.assertIn("pricing-pincer", found[1]["text"])
        self.proof(lead, "returns=A logo and a case study")
        self.assertEqual(codes(self.found()), ["free_not_recorded"])
        self.ok("set", "--write", "venture.name=Claimly")
        data = self.saved()
        data["pricing"]["pilot"] = {"discount_documented": True}
        state.save(self.state, data)
        self.assertEqual(codes(self.found()), ["free_not_recorded"], "a discount is recorded against a list price")
        data["pricing"]["pilot"]["list_price"] = 3000
        state.save(self.state, data)
        self.assertEqual(self.found(), [])
        self.proof(lead, "returns=")
        self.assertEqual(codes(self.found()), ["free_no_return"])
        data = self.saved()
        data["pricing"]["pilot"]["returns"] = ["logo"]
        state.save(self.state, data)
        self.assertEqual(self.found(), [], "the return may be named in pricing")
        self.proof(lead, "consideration=paid")
        data = self.saved()
        data["pricing"]["pilot"] = {}
        state.save(self.state, data)
        self.assertEqual(self.found(), [])

    def test_the_proof_record_is_the_one_proof_of_value_keeps(self):
        other = read_json(os.path.join(skill_folder("proof-of-value"), "data", "tables.json"))
        mine, theirs = self.tables["records"]["proof"], other["records"]["engagement"]
        self.assertEqual(mine["path"], theirs["path"])
        for name, rule in mine["fields"].items():
            self.assertEqual(rule, theirs["fields"][name], name)
        self.assertEqual(self.tables["considerations"], other["considerations"])
        self.refused("proof", "--lead", self.add_lead(), "end=soon")


class DealTest(DirectCase):
    def test_only_a_signature_or_a_payment_is_a_deal(self):
        lead = self.add_lead()
        self.settle(lead)
        self.move(lead, "deal", "2026-11-30")
        found = self.found("en")
        self.assertEqual(codes(found), ["deal_without_basis", "one_customer"])
        self.assertIn("What does it rest on", found[0]["text"])
        for basis, text in (("loi", "A letter of intent"), ("verbal", "A verbal promise")):
            self.move(lead, "deal", "2026-11-30", basis)
            found = self.found("en")
            self.assertEqual(codes(found, "ask"), ["deal_not_counted"], basis)
            self.assertIn("it rests on: %s. That is not a deal yet." % text, found[0]["text"])
        for basis in ("signed", "paid"):
            self.move(lead, "deal", "2026-11-30", basis)
            self.assertEqual(codes(self.found(), "ask"), [], basis)

    def test_a_customer_keeps_being_checked_and_a_stopped_lead_does_not(self):
        lead = self.add_lead()
        self.ok("set", "--write", "sales.stage_days=30")
        self.move(lead, "deal", "2026-11-29", "loi")
        self.move(lead, "onboarded", "2026-11-30")
        self.assertEqual(codes(self.found()), ["deal_not_counted"])
        self.ok("stop", "--write", "--lead", lead, "--kind", "released", "--reason", "process")
        self.assertEqual(self.found(), [])

    def test_a_lead_before_the_deal_is_not_asked_what_it_rests_on(self):
        lead = self.add_lead()
        self.settle(lead)
        self.proof(lead, "kpi=x", "end=2027-02-15", "consideration=paid")
        self.move(lead, "pov", "2026-11-30")
        self.assertEqual(codes(self.found(), "ask"), [])


class WeekTest(DirectCase):
    def test_what_is_due_in_seven_days(self):
        leads = [self.add_lead(name, "sme") for name in ("Acme", "Bolt", "Core", "Dune", "Echo", "Flux")]
        self.step(leads[0], "2026-12-08", "on the last day")
        self.step(leads[1], "2026-12-09", "the day after")
        self.step(leads[2], "2026-11-28", "already late")
        self.step(leads[3], self.TODAY, "today")
        self.ok("stop", "--write", "--lead", leads[5], "--kind", "deferred", "--reason", "timing", "--revisit", "2026-12-08")
        payload = self.ok("week", "--lang", "en")
        self.assertEqual((payload["from"], payload["to"]), ("2026-12-01", "2026-12-08"))
        self.assertEqual([(row["name"], row["due"], row["overdue"]) for row in payload["due"]],
                         [("Core", "2026-11-28", True), ("Dune", "2026-12-01", False), ("Acme", "2026-12-08", False)])
        self.assertEqual(payload["due"][0], {"lead": leads[2], "name": "Core", "text": "already late", "due": "2026-11-28", "overdue": True})
        self.assertEqual(payload["unplanned"], [{"lead": leads[4], "name": "Echo"}])
        self.assertEqual(payload["revisit"], [{"lead": leads[5], "name": "Flux", "revisit": "2026-12-08", "reason": "Timing"}])
        self.assertEqual(payload["findings"], [])

    def test_ties_and_leads_to_come_back_to_later(self):
        one, two, three, four = [self.add_lead(name, "sme") for name in ("Acme", "Bolt", "Core", "Dune")]
        self.step(two, "2026-12-03")
        self.step(one, "2026-12-03")
        self.ok("stop", "--write", "--lead", three, "--kind", "deferred", "--reason", "budget", "--revisit", "2026-12-09")
        self.ok("stop", "--write", "--lead", four, "--kind", "released", "--reason", "product")
        payload = self.ok("week")
        self.assertEqual([row["lead"] for row in payload["due"]], [one, two])
        self.assertEqual((payload["revisit"], payload["unplanned"]), ([], []))
        later = self.ok("week", "--today", "2026-12-02")
        self.assertEqual([(row["name"], row["reason"]) for row in later["revisit"]], [("Core", "תקציב")])

    def test_leads_to_come_back_to_are_in_date_order(self):
        one, two = self.add_lead("Acme", "sme"), self.add_lead("Bolt", "sme")
        self.ok("stop", "--write", "--lead", one, "--kind", "deferred", "--reason", "budget", "--revisit", "2026-12-06")
        self.ok("stop", "--write", "--lead", two, "--kind", "deferred", "--reason", "budget", "--revisit", "2026-12-04")
        self.assertEqual([row["name"] for row in self.ok("week")["revisit"]], ["Bolt", "Acme"])

    def test_a_customer_is_not_on_the_list(self):
        lead = self.add_lead()
        self.move(lead, "deal", "2026-11-20", "paid")
        self.move(lead, "onboarded", "2026-11-25")
        payload = self.ok("week")
        self.assertEqual((payload["due"], payload["unplanned"], payload["revisit"]), ([], [], []))


class EffortTest(DirectCase):
    def setUp(self):
        super().setUp()
        self.one, self.two = self.add_lead(), self.add_lead("Bolt", "sme", "warm_contacts", "warm")
        self.move(self.one, "talked", "2026-11-05")
        self.log("date=2026-11-05", "kind=discovery", "lead=" + self.one, "minutes=45", "cost=120.5", "who=Dana")
        self.log("date=2026-11-06", "kind=followup", "lead=" + self.one, "minutes=15", "who=Dana")
        self.log("date=2026-11-06", "kind=discovery", "lead=" + self.two, "minutes=30", "who=Omer")
        self.log("date=2026-11-07", "kind=outreach", "minutes=20", "phase=pre")

    def test_summed_by_phase_with_the_total(self):
        payload = self.ok("effort", "--lang", "en")
        self.assertEqual(payload["by"], "phase")
        self.assertEqual([(g["key"], g["name"], g["count"], g["minutes"], g["cost"]) for g in payload["groups"]],
                         [("sale", "The sale", 2, 60, 120.5), ("pre", "Before the sale", 2, 50, 0)])
        self.assertEqual(payload["total"], {"count": 4, "minutes": 110, "cost": 120.5})
        self.assertEqual(payload["findings"], [])

    def test_summed_every_other_way(self):
        by_lead = self.ok("effort", "--by", "lead")["groups"]
        self.assertEqual([(g["key"], g["name"], g["minutes"]) for g in by_lead], [(self.one, "Acme", 60), (self.two, "Bolt", 30), (None, None, 20)])
        by_channel = self.ok("effort", "--by", "channel", "--lang", "en")["groups"]
        self.assertEqual([(g["key"], g["minutes"]) for g in by_channel], [("event", 60), ("warm_contacts", 30), (None, 20)])
        self.assertEqual([g["name"] for g in by_channel], ["Events and meetups", "Warm contacts", None])
        by_kind = self.ok("effort", "--by", "kind", "--lang", "en")["groups"]
        self.assertEqual([(g["key"], g["name"], g["count"]) for g in by_kind],
                         [("discovery", "Discovery call", 2), ("outreach", "Outreach", 1), ("followup", "Follow-up and summary", 1)])
        by_who = self.ok("effort", "--by", "who")["groups"]
        self.assertEqual([(g["key"], g["name"]) for g in by_who], [("Dana", "Dana"), ("Omer", "Omer"), (None, None)])
        by_stage = self.ok("effort", "--by", "stage", "--lang", "en")["groups"]
        self.assertEqual([(g["key"], g["name"]) for g in by_stage], [("talked", "Conversation held"), ("listed", "Lead on the list"), (None, None)])
        self.assertTrue(self.refused("effort", "--by", "mood").startswith("usage: direct"))

    def test_kinds_of_action_that_repeat(self):
        payload = self.ok("effort", "--lang", "en")
        self.assertEqual(payload["repeats"], [{"kind": "discovery", "name": "Discovery call", "count": 2, "minutes": 75}])
        self.log("date=2026-11-08", "kind=outreach", "minutes=10")
        self.assertEqual([row["kind"] for row in self.ok("effort")["repeats"]], ["discovery", "outreach"])

    def test_an_action_with_no_duration_is_asked_about(self):
        self.log("date=2026-11-08", "kind=research", "lead=" + self.one)
        code, payload = self.run_json("effort")
        self.assertEqual((code, codes(payload["findings"])), (1, ["actions_without_effort"]))
        self.assertEqual(payload["groups"][0]["unmeasured"], 1)

    def test_an_empty_log(self):
        state.save(self.state, state.new_state())
        payload = self.ok("effort")
        self.assertEqual((payload["groups"], payload["repeats"]), ([], []))
        self.assertEqual(payload["total"], {"count": 0, "minutes": 0, "cost": 0})


class CutterTest(DirectCase):
    def deal(self, name, stages, basis="paid"):
        lead = self.add_lead(name, "sme")
        for stage in stages:
            self.move(lead, stage, "2026-11-20")
        self.move(lead, "deal", "2026-11-25", basis)
        return lead

    def test_no_deal_no_path(self):
        self.add_lead()
        payload = self.ok("cutter")
        self.assertEqual((payload["deals"], payload["paths"], payload["findings"]), (0, [], []))

    def test_a_path_that_repeats_is_put_to_the_founder(self):
        self.deal("Acme", ("talked", "qualified"))
        self.deal("Bolt", ("talked", "qualified"))
        self.deal("Core", ("contacted", "talked"))
        self.deal("Dune", ("talked", "qualified"), basis="loi")
        code, payload = self.run_json("cutter", "--lang", "en")
        self.assertEqual((code, payload["deals"]), (0, 3))
        self.assertEqual(payload["paths"][0], {"deals": 2, "stages": ["listed", "talked", "qualified", "deal"],
                                               "path": ["Lead on the list", "Conversation held", "Qualified lead", "Deal"]})
        self.assertEqual(payload["paths"][1]["deals"], 1)
        self.assertEqual(len(payload["paths"]), 2)
        self.assertEqual(codes(payload["findings"], "note"), ["path_repeats"])
        self.assertEqual(payload["findings"][0]["text"], "This path repeated in 2 deals: Lead on the list, Conversation held, Qualified lead, "
                                                         "Deal. Is it steady enough to document as a process?")
        hebrew = self.ok("cutter")
        self.assertEqual(hebrew["paths"][0]["path"][0], "ליד ברשימה")

    def test_a_path_taken_once_is_shown_and_not_asked_about(self):
        self.deal("Acme", ("talked",))
        payload = self.ok("cutter")
        self.assertEqual((payload["deals"], len(payload["paths"]), payload["findings"]), (1, 1, []))


class ListsTest(DirectCase):
    def test_what_to_do_and_what_to_avoid_comes_with_its_source(self):
        rules = self.ok("conduct", "--lang", "en")["items"]
        self.assertEqual(len(rules), 22)
        self.assertEqual(sorted({rule["phase"] for rule in rules}), ["always", "post", "pre", "sale"])
        for rule in rules:
            self.assertEqual(sorted(rule), ["id", "phase", "source", "text"])
        self.assertEqual(rules[0], {"id": "founders_sell", "phase": "pre", "source": "The sales guide",
                                    "text": "The founders sell themselves. The sale is not handed to an employee or an outside party "
                                            "before they have learned to sell."})

    def test_every_rule_of_conduct_comes_from_the_authors_own_material(self):
        outside = ("YC", "Y Combinator", "a16z", "First Round", "Bessemer", "Sequoia", "Paul Graham", "SignalFire", "Bain", "Lenny",
                   "Unusual", "Founding Sales", "Steve Blank")
        for rule in self.tables["conduct"]:
            for name in outside:
                self.assertNotIn(name, rule["source_en"] + rule["en"] + rule["source_he"] + rule["he"], rule["id"])
        for number in ("90", "2.5%", "תשעים"):
            for rule in self.tables["conduct"]:
                self.assertNotIn(number, rule["he"] + rule["en"], "a number from an outside source")

    def test_the_process_and_the_stages(self):
        process = self.ok("process", "--lang", "en")["items"]
        self.assertEqual([(row["id"], row["text"]) for row in process],
                         [("pre", "Before the sale"), ("sale", "The sale"), ("post", "After the sale")])
        self.assertEqual(process[1]["skills"], "sales-call, coalition-selling, proof-of-value, pricing-pincer")
        stages = self.ok("stages")["items"]
        self.assertEqual(len(stages), 8)
        self.assertEqual(stages[4]["enter"], "יש על הליד מספיק מידע, והוא תואם את פרופיל הלקוח.")


class ReferTest(DirectCase):
    def kept(self):
        return self.saved().get("referrals")

    def open_proof(self, lead):
        """A Proof of Value that another skill opened: the guard of this skill never saw it."""
        data = self.saved()
        data["leads"][0]["stage"] = "pov"
        data["leads"][0]["history"].append({"stage": "pov", "date": "2026-11-30"})
        state.save(self.state, data)
        self.step(lead, "2026-12-06")

    def test_a_proof_of_value_with_no_measure_or_no_end_is_referred(self):
        lead = self.add_lead()
        self.settle(lead)
        self.assertIsNone(self.kept())
        self.open_proof(lead)
        self.assertEqual(self.kept(), {"direct-sales": {"at": self.TODAY, "items": [
            {"code": "pov_without_measure", "about": "Acme"}, {"code": "pov_without_end", "about": "Acme"}], "since": []}})
        self.proof(lead, "kpi=Triage in 4 hours")
        self.assertEqual(self.kept()["direct-sales"]["items"], [{"code": "pov_without_end", "about": "Acme"}])
        self.proof(lead, "end=2027-02-15", "consideration=paid")
        self.assertIsNone(self.kept())

    def test_a_free_proof_of_value_that_pricing_has_not_recorded_is_referred(self):
        lead = self.add_lead()
        self.settle(lead)
        self.proof(lead, "kpi=Triage in 4 hours", "end=2027-02-15", "consideration=free", "returns=A logo and a case study")
        self.assertEqual(self.kept()["direct-sales"]["items"], [{"code": "free_not_recorded", "about": "Acme"}])
        data = self.saved()
        data["pricing"]["pilot"] = {"discount_documented": True, "list_price": 3000}
        state.save(self.state, data)
        self.step(lead, "2026-12-07")
        self.assertIsNone(self.kept())


if __name__ == "__main__":
    unittest.main()
