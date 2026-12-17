"""funnel-pipeline: the funnel in counts, the reasons leads stop, the channel behind every deal, and the cost of a customer."""

import unittest
from decimal import Decimal

from helpers import SkillWorkspace, codes

STAGES = ["listed", "contacted", "replied", "talked", "qualified", "pov", "deal", "onboarded"]


class FunnelCase(SkillWorkspace):
    SKILL, PACKAGE = "funnel-pipeline", "funnel_engine"

    def move(self, lead, stage, today, basis=None):
        argv = ["move", "--write", "--today", today, "--lead", lead, "--stage", stage] + (["--basis", basis] if basis else [])
        return self.ok(*argv)

    def stop(self, lead, reason, today="2026-11-01", kind="released", note=None, revisit=None):
        argv = ["stop", "--write", "--today", today, "--lead", lead, "--kind", kind, "--reason", reason]
        return self.ok(*argv + (["--note", note] if note else []) + (["--revisit", revisit] if revisit else []))

    def log(self, *pairs):
        return self.ok("log", "--write", "--add", *pairs)["added"]

    def setup_numbers(self, *pairs):
        return self.ok("setup", "--write", *pairs)["record"]

    def view(self, command, lang="en", write=False):
        return self.run_json(command, "--lang", lang, *(["--write"] if write else []))

    def found(self, command, severity=None):
        return codes(self.view(command)[1]["findings"], severity)

    def text(self, command, code, lang="en"):
        return [entry["text"] for entry in self.view(command, lang)[1]["findings"] if entry["code"] == code][0]

    def deal(self, name, channel="event", source="cold", basis="signed", start="2026-10-01", day="2026-10-20"):
        lead = self.add_lead(name, "sme", channel, source, today=start)
        self.move(lead, "deal", day, basis)
        return lead


class TablesTest(FunnelCase):
    def test_the_model_the_terms_and_the_shared_lists(self):
        for command, size in {"model": 8, "terms": 4, "stages": 8, "reasons": 4, "channels": 13}.items():
            self.assertEqual(len(self.ok(command)["items"]), size, command)
        self.assertEqual(self.ok("model", "--lang", "en")["items"][6],
                         {"id": "rule", "text": "The customer acquisition cost should be far below the customer's lifetime value."})
        terms = self.ok("terms", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in terms], ["reached", "deal", "cost", "value"])
        self.assertIn("The number is the founder's, and the engine does not compute it.", terms[3]["means"])
        self.assertEqual(self.ok("terms")["items"][2]["text"], "עלות רכישת לקוח")
        self.assertEqual([row["id"] for row in self.ok("stages")["items"]], STAGES)
        self.assertEqual([row["id"] for row in self.ok("reasons")["items"]], ["product", "process", "timing", "budget"])
        self.assertTrue(self.refused("ratio").startswith("usage: funnel"))


class PictureTest(FunnelCase):
    def test_an_empty_funnel_asks_for_the_leads(self):
        code, payload = self.view("picture")
        self.assertEqual((code, payload["leads"], payload["deals"], payload["sides"], payload["loop"]),
                         (1, 0, 0, [], {"referred": 0, "by": []}))
        self.assertEqual([row["id"] for row in payload["stages"]], STAGES)
        self.assertEqual(payload["stages"][0], {"id": "listed", "name": "Lead on the list", "enter": "The lead is on the target list.",
                                                "reached": 0, "went_on": 0, "now": 0, "stopped": 0, "reasons": {}, "actions": 0,
                                                "minutes": 0, "cost": 0})
        self.assertIsNone(payload["stages"][7]["went_on"])
        self.assertEqual(codes(payload["findings"]), ["no_leads"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "There are no leads in the venture file. Recording starts with the first lead: who are the leads, "
                                 "and which channel did each come from?"))

    def test_every_stage_is_counted_and_never_shown_as_a_percentage(self):
        one, two, three, four = (self.add_lead(name, "sme") for name in ("Acme", "Bolt", "Core", "Dune"))
        self.move(one, "contacted", "2026-11-02")
        self.move(one, "talked", "2026-11-05")
        self.move(two, "contacted", "2026-11-03")
        self.move(three, "qualified", "2026-11-04")
        self.stop(two, "timing")
        code, payload = self.view("picture")
        rows = {row["id"]: row for row in payload["stages"]}
        self.assertEqual([(row["reached"], row["went_on"], row["now"], row["stopped"]) for row in payload["stages"]],
                         [(4, 3, 1, 0), (3, 2, 0, 1), (2, 2, 0, 0), (2, 1, 1, 0), (1, 0, 1, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, None, 0, 0)])
        self.assertEqual(rows["contacted"]["reasons"], {"timing": 1})
        self.assertEqual((payload["leads"], payload["deals"]), (4, 0))
        self.assertNotIn("%", str(payload))
        self.assertEqual(self.view("picture", "he")[1]["stages"][3]["name"], "שיחה התקיימה")
        self.assertEqual(four, "L4")

    def test_the_stage_where_most_leads_stopped(self):
        leads = [self.add_lead(name, "sme") for name in ("Acme", "Bolt", "Core", "Dune", "Echo", "Fern")]
        self.assertNotIn("most_drop", self.found("picture"))
        for lead in leads[:3]:
            self.move(lead, "talked", "2026-11-05")
        self.stop(leads[0], "budget")
        self.stop(leads[1], "product")
        self.stop(leads[2], "budget")
        self.stop(leads[3], "timing")
        self.stop(leads[4], "timing")
        entry = [row for row in self.view("picture")[1]["findings"] if row["code"] == "most_drop"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", 'Most leads stopped at the stage "Conversation held": 3 of the 3 that reached it. '
                                  "The reasons: Product: 1, Budget: 2."))
        self.stop(leads[5], "process")
        self.assertEqual(self.text("picture", "most_drop"),
                         'Most leads stopped at the stage "Lead on the list": 3 of the 6 that reached it. The reasons: Process: 1, Timing: 2.')
        self.assertIn('הכי הרבה לידים נעצרו בשלב "ליד ברשימה": 3 מתוך 6 שהגיעו אליו. הסיבות: תהליך: 1, תזמון: 2.',
                      self.text("picture", "most_drop", "he"))

    def test_the_stage_that_took_the_most_effort(self):
        one, two = self.add_lead("Acme", "sme"), self.add_lead("Bolt", "sme")
        self.log("date=2026-11-02", "kind=research", "lead=" + one, "minutes=30", "cost=10")
        self.log("date=2026-11-02", "kind=research", "minutes=500")
        self.assertEqual(self.text("picture", "most_effort"), 'The stage that took the most effort: "Lead on the list". Minutes: 30, actions: 1.')
        self.move(one, "talked", "2026-11-05")
        self.move(two, "talked", "2026-11-05")
        self.log("date=2026-11-05", "kind=call", "lead=" + one, "minutes=20", "cost=5")
        self.log("date=2026-11-06", "kind=call", "lead=" + two, "minutes=10.5")
        payload = self.view("picture")[1]
        rows = {row["id"]: row for row in payload["stages"]}
        self.assertEqual((rows["listed"]["actions"], rows["listed"]["minutes"], rows["listed"]["cost"]), (1, 30, 10))
        self.assertEqual((rows["talked"]["actions"], rows["talked"]["minutes"], rows["talked"]["cost"]), (2, Decimal("30.5"), 5))
        entry = [row for row in payload["findings"] if row["code"] == "most_effort"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", 'The stage that took the most effort: "Conversation held". Minutes: 30.5, actions: 2.'))
        self.assertNotIn("effort_unmeasured", codes(payload["findings"]))

    def test_an_action_with_no_duration_is_asked_about(self):
        lead = self.add_lead("Acme", "sme")
        self.log("date=2026-11-02", "kind=research", "lead=" + lead)
        self.log("date=2026-11-03", "kind=research")
        entry = [row for row in self.view("picture")[1]["findings"] if row["code"] == "effort_unmeasured"][0]
        self.assertEqual((entry["severity"], entry["text"]), ("ask", "Actions logged with no duration: 2. How long did each take?"))
        self.assertNotIn("most_effort", self.found("picture"))

    def test_only_a_signature_or_a_payment_counts_as_a_deal(self):
        self.deal("Acme", basis="signed")
        self.deal("Bolt", basis="paid")
        self.deal("Core", basis="loi")
        self.deal("Dune", basis="verbal")
        late = self.deal("Echo", basis="signed")
        self.move(late, "onboarded", "2026-11-10")
        open_one = self.add_lead("Fern", "sme")
        self.move(open_one, "pov", "2026-11-11")
        payload = self.view("picture")[1]
        self.assertEqual((payload["leads"], payload["deals"]), (6, 3))
        entry = [row for row in payload["findings"] if row["code"] == "deals_on_promise"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", "Leads at the deal stage that were not counted as a deal, because there is no signature and no "
                                  "payment: Core, Dune."))
        self.assertEqual(payload["stages"][6]["reached"], 5)

    def test_the_return_loop(self):
        self.add_lead("Fern", "sme")
        self.assertNotIn("no_return_loop", self.found("picture"))
        customer = self.deal("Acme")
        entry = [row for row in self.view("picture")[1]["findings"] if row["code"] == "no_return_loop"][0]
        self.assertEqual(entry["severity"], "note")
        self.assertTrue(entry["text"].startswith("No lead is recorded as coming from an existing customer."))
        other = self.deal("Bolt")
        self.ok("lead", "--write", "--add", "name=Core", "customer_type=sme", "channel=warm_contacts", "source=warm", "referred_by=" + customer)
        self.ok("lead", "--write", "--add", "name=Dune", "customer_type=sme", "channel=warm_contacts", "source=warm", "referred_by=" + other)
        self.ok("lead", "--write", "--add", "name=Echo", "customer_type=sme", "channel=warm_contacts", "source=warm", "referred_by=" + customer)
        payload = self.view("picture")[1]
        self.assertEqual(payload["loop"], {"referred": 3, "by": ["Acme", "Bolt"]})
        self.assertNotIn("no_return_loop", codes(payload["findings"]))
        self.refused("lead", "--add", "name=Gold", "customer_type=sme", "channel=event", "source=cold", "referred_by=L99")

    def test_a_marketplace_has_a_funnel_for_each_side(self):
        one, two, three = self.add_lead("Acme", "sme"), self.add_lead("Bolt", "sme"), self.add_lead("Core", "sme")
        self.ok("lead", "--write", "--id", one, "segment=supply")
        self.ok("lead", "--write", "--id", two, "segment=demand")
        self.move(two, "talked", "2026-11-05")
        payload = self.view("picture")[1]
        self.assertEqual(payload["sides"], [])
        self.assertNotIn("leads_without_side", codes(payload["findings"]))
        self.assertEqual(self.setup_numbers("sides=supply, demand")["sides"], ["supply", "demand"])
        code, payload = self.view("picture")
        self.assertEqual([side["segment"] for side in payload["sides"]], ["supply", "demand"])
        self.assertEqual([[row["reached"] for row in side["stages"]][:4] for side in payload["sides"]], [[1, 0, 0, 0], [1, 1, 1, 1]])
        self.assertEqual(payload["stages"][0]["reached"], 3)
        entry = [row for row in payload["findings"] if row["code"] == "leads_without_side"][0]
        self.assertEqual((code, entry["severity"], entry["text"]),
                         (1, "ask", "Leads that belong to no side of the marketplace: Core. Which side does each belong to?"))
        self.ok("lead", "--write", "--id", three, "segment=demand")
        self.assertNotIn("leads_without_side", self.found("picture"))


class WhyTest(FunnelCase):
    def test_no_lead_was_stopped(self):
        self.add_lead("Acme", "sme")
        code, payload = self.view("why")
        self.assertEqual((code, payload["stopped"], payload["findings"]), (0, 0, []))
        self.assertEqual([(group["id"], group["count"], group["leads"]) for group in payload["reasons"]],
                         [("product", 0, []), ("process", 0, []), ("timing", 0, []), ("budget", 0, [])])

    def test_the_stopped_leads_by_reason(self):
        one, two, three = self.add_lead("Acme", "sme"), self.add_lead("Bolt", "sme"), self.add_lead("Core", "sme")
        self.move(one, "talked", "2026-11-05")
        self.stop(one, "budget", note="No budget this year")
        self.stop(two, "timing", kind="deferred", revisit="2027-03-01")
        code, payload = self.view("why")
        self.assertEqual((code, payload["stopped"]), (1, 2))
        groups = {group["id"]: group for group in payload["reasons"]}
        self.assertEqual(groups["budget"], {"id": "budget", "name": "Budget", "count": 1,
                                            "leads": [{"name": "Acme", "stage": "Conversation held", "kind": "Released",
                                                       "note": "No budget this year", "revisit": None}]})
        self.assertEqual(groups["timing"]["leads"], [{"name": "Bolt", "stage": "Lead on the list", "kind": "Deferred", "note": None,
                                                      "revisit": "2027-03-01"}])
        self.assertEqual(codes(payload["findings"]), ["stops_without_note"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "Leads that were stopped with no explanation in words: Bolt. What happened with each?"))
        self.stop(three, "budget", note="Frozen hiring")
        self.stop(two, "timing", kind="deferred", note="After the merger")
        code, payload = self.view("why")
        self.assertEqual((code, codes(payload["findings"])), (0, ["common_reason"]))
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("note", "The reason that repeats most: Budget, in 2 leads."))
        self.assertEqual(self.view("why", "he")[1]["findings"][0]["text"], "הסיבה שחוזרת הכי הרבה: תקציב, ב-2 לידים.")
        self.assertEqual([row["name"] for row in groups["budget"]["leads"]], ["Acme"])
        self.assertEqual([row["name"] for row in self.view("why")[1]["reasons"][3]["leads"]], ["Acme", "Core"])

    def test_the_first_reason_in_the_table_wins_a_tie(self):
        for name, reason in (("Acme", "timing"), ("Bolt", "timing"), ("Core", "process"), ("Dune", "process")):
            self.stop(self.add_lead(name, "sme"), reason, note="said so")
        self.assertEqual(self.text("why", "common_reason"), "The reason that repeats most: Process, in 2 leads.")


class TraceTest(FunnelCase):
    def test_with_no_deal_there_is_nothing_to_trace(self):
        self.add_lead("Acme", "sme")
        self.deal("Bolt", basis="loi")
        code, payload = self.view("trace")
        self.assertEqual((code, payload["deals"], codes(payload["findings"])), (0, [], ["no_deals_yet"]))
        self.assertEqual(payload["findings"][0]["severity"], "note")
        self.assertEqual(payload["channels"], [{"id": "event", "name": "Events and meetups", "leads": 2, "deals": 0}])

    def test_every_deal_is_traced_back_to_its_channel(self):
        one = self.add_lead("Acme", "sme", "warm_contacts", "warm", today="2026-10-01")
        self.move(one, "talked", "2026-10-08")
        self.move(one, "deal", "2026-10-20", "signed")
        self.move(one, "onboarded", "2026-11-02")
        two = self.add_lead("Bolt", "sme", "event", "cold", today="2026-10-05")
        self.move(two, "onboarded", "2026-10-25", "paid")
        self.add_lead("Core", "sme", "event", "cold")
        self.add_lead("Dune", "sme", "attache", "cold")
        code, payload = self.view("trace")
        self.assertEqual(code, 0)
        self.assertEqual(payload["deals"], [
            {"lead": one, "name": "Acme", "channel": "Warm contacts", "source": "Warm contact", "days": 19,
             "path": ["Lead on the list", "Conversation held", "Deal", "Onboarded"]},
            {"lead": two, "name": "Bolt", "channel": "Events and meetups", "source": "Cold approach", "days": 20,
             "path": ["Lead on the list", "Onboarded"]}])
        self.assertEqual([(row["id"], row["leads"], row["deals"]) for row in payload["channels"]],
                         [("warm_contacts", 1, 1), ("attache", 1, 0), ("event", 2, 1)])
        self.assertEqual(payload["findings"], [])
        self.assertEqual(self.view("trace", "he")[1]["deals"][0]["channel"], "חיבורים חמים")

    def test_deals_that_all_came_from_one_channel(self):
        self.deal("Acme")
        self.assertEqual(self.found("trace"), [])
        self.deal("Bolt")
        self.add_lead("Core", "sme", "warm_contacts", "warm")
        entry = self.view("trace")[1]["findings"][0]
        self.assertEqual((entry["code"], entry["severity"], entry["text"]),
                         ("one_channel", "note", "All 2 deals that count came from one channel: Events and meetups."))
        self.assertEqual(self.view("trace", "he")[1]["findings"][0]["text"], "כל 2 העסקאות שנספרות הגיעו מערוץ אחד: אירועים ומפגשים.")
        self.deal("Dune", channel="warm_contacts", source="warm")
        self.assertEqual(self.found("trace"), [])


class CostTest(FunnelCase):
    def spend(self):
        one, two = self.deal("Acme"), self.add_lead("Bolt", "sme")
        three = self.add_lead("Core", "sme", "warm_contacts", "warm")
        self.log("date=2026-10-10", "kind=call", "lead=" + one, "minutes=90", "cost=100")
        self.log("date=2026-10-11", "kind=call", "lead=" + two, "minutes=30")
        self.log("date=2026-10-12", "kind=call", "lead=" + three, "minutes=60", "cost=40")
        return one, two, three

    def test_without_an_hourly_price_the_cost_is_minutes_and_money_paid_out(self):
        self.spend()
        code, payload = self.view("cost")
        self.assertEqual((code, payload["hour_cost"], payload["lifetime_value"]), (1, None, None))
        self.assertEqual(payload["overall"], {"leads": 3, "deals": 1, "minutes": 180, "paid": 140, "total": None, "per_deal": None})
        self.assertEqual(codes(payload["findings"]), ["no_hour_cost", "no_lifetime_value", "channel_without_deal"])
        self.assertEqual([entry["severity"] for entry in payload["findings"]], ["ask", "ask", "note"])
        self.assertTrue(payload["findings"][0]["text"].startswith("What does an hour of a founder cost?"))
        self.assertTrue(payload["findings"][1]["text"].startswith("What is the customer's lifetime value, by your estimate?"))
        self.assertEqual(payload["findings"][2]["text"], "The channel Warm contacts took 60 minutes and 40 in money paid out, and no "
                                                         "deal that counts has come from it yet.")

    def test_the_cost_of_a_customer_includes_the_founders_time(self):
        self.spend()
        self.assertEqual(self.setup_numbers("hour_cost=120", "lifetime_value=5000"), self.saved()["funnel"]["setup"])
        code, payload = self.view("cost")
        self.assertEqual((code, payload["hour_cost"], payload["lifetime_value"]), (0, 120, 5000))
        self.assertEqual(payload["overall"], {"leads": 3, "deals": 1, "minutes": 180, "paid": 140, "total": 500, "per_deal": 500})
        self.assertEqual(payload["channels"], [
            {"leads": 1, "deals": 0, "minutes": 60, "paid": 40, "total": 160, "per_deal": None, "id": "warm_contacts", "name": "Warm contacts"},
            {"leads": 2, "deals": 1, "minutes": 120, "paid": 100, "total": 340, "per_deal": 340, "id": "event", "name": "Events and meetups"}])
        self.assertEqual(codes(payload["findings"]), ["channel_without_deal"])
        self.deal("Dune")
        self.deal("Echo")
        payload = self.view("cost")[1]
        self.assertEqual((payload["channels"][1]["deals"], payload["channels"][1]["per_deal"]), (3, Decimal("113.33")))
        self.assertEqual(payload["overall"]["per_deal"], Decimal("166.67"))

    def test_a_cost_above_the_lifetime_value_is_asked_about(self):
        self.spend()
        self.setup_numbers("hour_cost=120", "lifetime_value=340")
        self.assertNotIn("cost_above_value", self.found("cost"))
        self.setup_numbers("lifetime_value=339.99")
        code, payload = self.view("cost")
        entry = [row for row in payload["findings"] if row["code"] == "cost_above_value"][0]
        self.assertEqual((code, entry["severity"], entry["text"]),
                         (1, "ask", "The customer acquisition cost in the channel Events and meetups is 340.00, more than the "
                                    "lifetime value you gave, 339.99. What changes: the channel, the price or the value?"))
        self.assertIn("עלות רכישת לקוח בערוץ אירועים ומפגשים היא 340.00", self.text("cost", "cost_above_value", "he"))

    def test_a_channel_with_no_effort_and_no_deal_is_not_noted(self):
        self.add_lead("Acme", "sme")
        self.setup_numbers("hour_cost=120")
        code, payload = self.view("cost")
        self.assertEqual((code, payload["findings"]), (0, []))
        self.assertEqual(payload["channels"][0]["total"], 0)

    def test_what_was_not_measured_and_what_belongs_to_no_lead(self):
        lead = self.add_lead("Acme", "sme")
        self.setup_numbers("hour_cost=120")
        self.log("date=2026-11-02", "kind=research", "lead=" + lead)
        self.log("date=2026-11-03", "kind=research", "minutes=15")
        self.log("date=2026-11-04", "kind=research", "minutes=15")
        payload = self.view("cost")[1]
        asked = {entry["code"]: entry for entry in payload["findings"]}
        self.assertEqual(sorted(asked), ["effort_unattributed", "effort_unmeasured"])
        self.assertEqual((asked["effort_unmeasured"]["severity"], asked["effort_unmeasured"]["text"]),
                         ("ask", "Actions logged with no duration: 1. How long did each take?"))
        self.assertEqual((asked["effort_unattributed"]["severity"], asked["effort_unattributed"]["text"]),
                         ("note", "Actions not logged on a lead, and so not included in the cost of any channel: 2."))
        self.assertEqual(payload["overall"]["minutes"], 0)

    def test_the_cost_is_kept_for_the_pricing_skill(self):
        self.spend()
        self.setup_numbers("hour_cost=120", "lifetime_value=5000")
        self.view("cost")
        self.assertNotIn("acquisition", self.saved()["funnel"])
        payload = self.view("cost", write=True)[1]
        self.assertEqual(payload["written"], self.state)
        self.assertEqual(self.saved()["funnel"]["acquisition"],
                         {"as_of": self.TODAY, "hour_cost": 120, "per_deal": 500, "channels": {"warm_contacts": None, "event": 340}})

    def test_the_numbers_are_the_founders_and_are_checked(self):
        for pair in ("hour_cost=-1", "hour_cost=a lot", "lifetime_value=big", "margin=40"):
            self.refused("setup", pair)
        self.add_lead("Acme", "sme")
        self.setup_numbers("hour_cost=0", "lifetime_value=0")
        payload = self.view("cost")[1]
        self.assertEqual((payload["hour_cost"], payload["lifetime_value"], codes(payload["findings"])), (None, None, ["no_hour_cost"]))
        self.assertEqual(self.view("cost")[1]["overall"]["total"], None)


class RepeatsTest(FunnelCase):
    def test_actions_that_repeat_at_one_stage_are_candidates_for_a_process(self):
        one, two = self.add_lead("Acme", "sme"), self.add_lead("Bolt", "sme")
        self.log("date=2026-11-02", "kind=research", "lead=" + one, "minutes=30")
        self.log("date=2026-11-03", "kind=outreach", "lead=" + one, "minutes=10")
        code, payload = self.view("repeats")
        self.assertEqual((code, payload["candidates"], payload["findings"]), (0, [], []))
        self.log("date=2026-11-03", "kind=research", "lead=" + two, "minutes=20")
        self.log("date=2026-11-04", "kind=outreach", "lead=" + two)
        self.move(one, "talked", "2026-11-05")
        self.log("date=2026-11-05", "kind=research", "lead=" + one, "minutes=500")
        for minutes in ("5", "5", "5"):
            self.log("date=2026-11-06", "kind=followup", "minutes=" + minutes)
        code, payload = self.view("repeats")
        self.assertEqual(code, 1)
        self.assertEqual(payload["candidates"], [
            {"stage": "listed", "kind": "research", "count": 2, "minutes": 50, "kind_name": "Lead research", "stage_name": "Lead on the list"},
            {"stage": None, "kind": "followup", "count": 3, "minutes": 15, "kind_name": "Follow-up and summary", "stage_name": None},
            {"stage": "listed", "kind": "outreach", "count": 2, "minutes": 10, "kind_name": "Outreach", "stage_name": "Lead on the list"}])
        self.assertEqual((payload["findings"][0]["code"], payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("process_candidates", "ask", "Actions that repeat at the same stage: 3. Which of them are steady enough to "
                                                       "document as a process, and what is worth automating?"))

    def test_candidates_with_the_same_minutes_are_ordered_by_count_and_then_by_kind(self):
        for kind, minutes in (("research", ["10", "10"]), ("outreach", ["10", "5", "5"]), ("prep", ["10", "10"])):
            for value in minutes:
                self.log("date=2026-11-02", "kind=" + kind, "minutes=" + value)
        self.assertEqual([(row["kind"], row["count"]) for row in self.view("repeats")[1]["candidates"]],
                         [("outreach", 3), ("prep", 2), ("research", 2)])


class ReferTest(FunnelCase):
    def kept(self):
        return self.saved().get("referrals")

    def spend(self):
        one, two = self.deal("Acme"), self.add_lead("Bolt", "sme")
        self.log("date=2026-10-10", "kind=call", "lead=" + one, "minutes=90", "cost=100")
        self.log("date=2026-10-11", "kind=call", "lead=" + two, "minutes=30")

    def test_a_channel_that_costs_more_than_the_lifetime_value_is_referred(self):
        self.spend()
        self.setup_numbers("hour_cost=120", "lifetime_value=340")
        self.assertIsNone(self.kept())
        self.setup_numbers("lifetime_value=339.99")
        self.assertEqual(self.kept(), {"funnel-pipeline": {"at": self.TODAY, "items": [
            {"code": "cost_above_value", "about": {"he": "אירועים ומפגשים", "en": "Events and meetups"}}], "since": []}})
        self.setup_numbers("lifetime_value=500")
        self.assertIsNone(self.kept())

    def test_looking_for_referrals_does_not_file_the_cost(self):
        self.spend()
        self.setup_numbers("hour_cost=120", "lifetime_value=100")
        self.assertEqual(sorted(self.saved()["funnel"]), ["setup"])
        self.assertEqual(self.view("cost", write=True)[0], 1)
        self.assertEqual(sorted(self.saved()["funnel"]), ["acquisition", "setup"])
        self.assertEqual(self.kept()["funnel-pipeline"]["items"][0]["code"], "cost_above_value")

    def test_a_venture_with_no_numbers_refers_nothing(self):
        self.spend()
        self.assertIsNone(self.kept())
        self.setup_numbers("lifetime_value=100")
        self.assertIsNone(self.kept(), "with no price for a founder's hour there is no cost to compare")


if __name__ == "__main__":
    unittest.main()
