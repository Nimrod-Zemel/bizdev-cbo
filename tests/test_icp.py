"""icp-friction: the living profile, the conversations behind it, the signs and the channels."""

import unittest

from helpers import SHARED, SkillWorkspace, codes, state


class IcpCase(SkillWorkspace):
    SKILL, PACKAGE = "icp-friction", "icp_engine"

    def criterion(self, text, today="2026-11-20", source="the founder's assumption", date=None):
        return self.ok("criterion", "--write", "--today", today, "--add", "source=" + source, "date=" + (date or today),
                       "--stdin", stdin=text)["added"]["id"]

    def talk(self, lead, date, *pairs):
        return self.ok("talk", "--write", "--add", "lead=" + lead, "date=" + date, "with=the buyer", *pairs)["added"]["id"]

    def profile(self, lang="he", today=None):
        argv = ["profile", "--lang", lang] + (["--today", today] if today else [])
        return self.run_text(*argv)

    def profile_findings(self, lang="he"):
        return self.run_json("profile", "--out", self.folder + "/profile.md", "--lang", lang)[1]["findings"]


class CriteriaTest(IcpCase):
    def test_a_criterion_needs_its_words_a_source_and_a_date(self):
        made = self.ok("criterion", "--write", "--add", "source=conversation C1", "date=2026-11-20", "--stdin",
                       stdin="  Insurers with a motor line  ")["added"]
        self.assertEqual(made, {"id": "K1", "source": "conversation C1", "date": "2026-11-20", "text": "Insurers with a motor line",
                                "created": self.TODAY})
        for argv in (["source=x", "date=2026-11-20"], ["text=x", "date=2026-11-20"], ["text=x", "source=y"],
                     ["text=x", "source=y", "date=last week"], ["text=x", "source=y", "date=2026-11-20", "status=maybe"]):
            self.refused("criterion", "--add", *argv)
        self.assertEqual(len(self.ok("criterion")["records"]), 1)

    def test_a_criterion_is_retired_and_never_deleted(self):
        one, two = self.criterion("Insurers with a motor line"), self.criterion("More than 50 claims handlers")
        self.ok("criterion", "--write", "--id", two, "status=retired")
        saved = self.saved()["icp"]["criteria"]
        self.assertEqual([(row["id"], row.get("status")) for row in saved], [(one, None), (two, "retired")])
        out = self.profile("en")[1]
        self.assertIn("| K1 | Insurers with a motor line | the founder's assumption | 2026-11-20 | 0 |\n", out)
        self.assertNotIn("| K2 |", out)
        self.assertIn("## Criteria retired from the profile\n\n- K2: More than 50 claims handlers\n", out)
        self.ok("criterion", "--write", "--id", two, "status=active")
        self.assertNotIn("retired from the profile", self.profile("en")[1])


class ProfileTest(IcpCase):
    def test_an_empty_profile_asks_how_the_customer_looks(self):
        code, out, _ = self.profile("en", "2026-12-01")
        self.assertEqual(code, 1)
        self.assertEqual(out, "# The customer profile\n\nThis is a living document. It sharpens after every conversation with the market, "
                              "and it is a hypothesis until customers' deeds support it.\n\n"
                              "As of 2026-12-01. Conversations so far: 0. Last change to the profile: none yet.\n\n"
                              "## The criteria\n\nThere are no criteria yet.\n")
        found = self.profile_findings("en")
        self.assertEqual(codes(found), ["no_criteria"])
        self.assertEqual(found[0]["severity"], "ask")

    def test_criteria_nothing_supports_are_named(self):
        one, two = self.criterion("Insurers with a motor line"), self.criterion("More than 50 claims handlers")
        found = self.profile_findings("en")
        self.assertEqual(codes(found), ["criteria_unsupported"])
        self.assertEqual(found[0]["text"], "Criteria no conversation supports yet: K1, K2. What in the conversations supports them, "
                                           "or are they still a hypothesis?")
        lead = self.add_lead()
        self.talk(lead, "2026-11-19", "supports=" + one)
        found = self.profile_findings("en")
        self.assertEqual((codes(found), found[0]["params"]["ids"]), (["criteria_unsupported"], "K2"))
        self.talk(lead, "2026-11-19", "supports=K1,K2")
        self.assertEqual(self.profile_findings(), [])
        out = self.profile("en")[1]
        self.assertIn("| K1 | Insurers with a motor line | the founder's assumption | 2026-11-20 | 2 |\n"
                      "| K2 | More than 50 claims handlers | the founder's assumption | 2026-11-20 | 1 |\n", out)

    def test_a_retired_criterion_is_not_asked_about(self):
        one = self.criterion("Insurers with a motor line")
        self.ok("criterion", "--write", "--today", "2026-11-20", "--id", one, "status=retired")
        self.assertEqual(codes(self.profile_findings()), ["no_criteria"])

    def test_a_conversation_newer_than_the_profile_sends_the_founder_back_to_it(self):
        one = self.criterion("Insurers with a motor line", today="2026-11-20")
        lead = self.add_lead()
        self.talk(lead, "2026-11-20", "supports=" + one)
        self.assertEqual(self.profile_findings(), [], "the same day is not newer")
        self.talk(lead, "2026-11-25", "supports=" + one)
        found = self.profile_findings("en")
        self.assertEqual(codes(found), ["profile_stale"])
        self.assertEqual(found[0]["text"], "The profile was not updated after the last conversation, of 2026-11-25. "
                                           "What is added, what is removed and what changed?")
        self.ok("criterion", "--write", "--today", "2026-11-26", "--id", one, "source=conversation C2")
        self.assertEqual(self.profile_findings(), [])
        self.assertIn("Last change to the profile: 2026-11-26.", self.profile("en")[1])

    def test_a_review_that_changed_nothing_is_recorded_too(self):
        one = self.criterion("Insurers with a motor line", today="2026-11-20")
        self.talk(self.add_lead(), "2026-11-25", "supports=" + one)
        self.assertEqual(codes(self.profile_findings()), ["profile_stale"])
        self.ok("set", "--write", "icp.reviewed=2026-11-24")
        self.assertEqual(codes(self.profile_findings()), ["profile_stale"], "the review came before the conversation")
        self.ok("set", "--write", "icp.reviewed=2026-11-25")
        self.assertEqual(self.profile_findings(), [])
        self.ok("set", "--write", "icp.reviewed=yesterday")
        self.assertEqual(codes(self.profile_findings()), ["profile_stale"], "a review needs a real date")

    def test_a_conversation_before_any_profile_asks_for_one(self):
        self.talk(self.add_lead(), "2026-11-25")
        self.assertEqual(codes(self.profile_findings()), ["no_criteria", "profile_stale"])

    def test_conversations_are_counted_by_segment_and_by_channel(self):
        one = self.criterion("Insurers")
        acme = self.add_lead("Acme", "enterprise", "event", "cold")
        bolt = self.add_lead("Bolt", "sme", "warm_contacts", "warm")
        core = self.add_lead("Core", "sme", "event", "cold")
        self.ok("lead", "--write", "--id", acme, "segment=insurers")
        self.ok("lead", "--write", "--id", core, "segment=insurers")
        self.ok("lead", "--write", "--id", bolt, "segment=brokers")
        for lead in (acme, core, bolt):
            self.talk(lead, "2026-11-19", "supports=" + one)
        self.ok("talk", "--write", "--add", "date=2026-11-19", "with=a founder at a meetup", "supports=" + one)
        out = self.profile("en")[1]
        self.assertTrue(out.endswith("## Conversations by segment\n\n| Segment | Conversations |\n| --- | --- |\n| insurers | 2 |\n"
                                     "| Not marked | 1 |\n| brokers | 1 |\n\n"
                                     "## Conversations by channel\n\n| Channel | Conversations |\n| --- | --- |\n"
                                     "| Events and meetups | 2 |\n| Not marked | 1 |\n| Warm contacts | 1 |\n"))
        self.assertIn("Conversations so far: 4.", out)
        self.assertIn("| אירועים ומפגשים | 2 |", self.profile()[1])

    def test_the_profile_in_hebrew(self):
        self.criterion("חברות ביטוח עם ענף רכב")
        out = self.profile()[1]
        self.assertTrue(out.startswith("# פרופיל הלקוח\n\nזה מסמך חי."))
        self.assertIn("| מספר | קריטריון | מקור | תאריך | שיחות שתומכות בו |", out)
        self.assertNotIn("שיחות לפי סגמנט", out, "there are no conversations yet")


class SignsTest(IcpCase):
    def test_deeds_are_counted_per_lead_and_by_currency(self):
        acme, bolt = self.add_lead(), self.add_lead("Bolt", "sme")
        self.talk(acme, "2026-11-10", "signs=time")
        self.talk(acme, "2026-11-24", "signs=time,money")
        self.talk(acme, "2026-11-17", "signs=time")
        self.talk(bolt, "2026-11-18")
        code, payload = self.run_json("signs", "--lang", "en")
        self.assertEqual((code, payload["conversations"], payload["without_a_sign"]), (0, 4, 1))
        self.assertEqual(payload["leads"][0], {"lead": acme, "name": "Acme", "stage": "listed", "conversations": 3,
                                               "signs": [{"id": "time", "name": "Time", "count": 3, "last": "2026-11-24"},
                                                         {"id": "money", "name": "Money", "count": 1, "last": "2026-11-24"}]})
        self.assertEqual(payload["leads"][1]["signs"], [])
        self.assertEqual(codes(payload["findings"], "note"), ["sign_to_pov"])
        self.assertEqual(payload["findings"][0]["text"], "With Acme signs of willingness to try or to pay appeared: Time, Money. "
                                                         "The next step is a Proof of Value, not a full deal.")
        self.assertNotIn("score", payload)

    def test_a_lead_already_in_a_proof_of_value_or_stopped_is_not_pointed_there(self):
        acme, bolt, core = self.add_lead(), self.add_lead("Bolt", "sme"), self.add_lead("Core", "sme")
        for lead in (acme, bolt, core):
            self.talk(lead, "2026-11-10", "signs=resources")
        data = self.saved()
        data["leads"][0]["stage"] = "qualified"
        data["leads"][1]["stage"] = "pov"
        data["leads"][2]["stopped"] = {"kind": "released", "reason": "product", "date": "2026-11-20", "at_stage": "listed"}
        from helpers import state
        state.save(self.state, data)
        found = self.ok("signs", "--lang", "en")["findings"]
        self.assertEqual(len(found), 1)
        self.assertIn("With Acme", found[0]["text"])

    def test_a_sign_is_one_of_the_four_currencies(self):
        lead = self.add_lead()
        self.refused("talk", "--add", "lead=" + lead, "date=2026-11-10", "with=x", "signs=enthusiasm")
        currencies = self.ok("currencies", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in currencies], ["time", "resources", "reputation", "money"])
        self.assertEqual(currencies[0]["example"], "A second meeting, with more people from the organization.")
        self.assertEqual(self.ok("signs")["leads"][0]["signs"], [])


class ChannelsTest(IcpCase):
    def test_the_first_check_is_the_founders_own_network(self):
        code, payload = self.run_json("channels", "--lang", "en")
        self.assertEqual(code, 1)
        self.assertEqual(codes(payload["findings"]), ["network_first", "channels_unplanned"])
        self.assertEqual(payload["findings"][0]["severity"], "ask")
        self.assertTrue(payload["findings"][0]["text"].startswith("The first check: does the founders' own network reach"))
        self.assertEqual(payload["findings"][1]["text"],
                         "Channels with no people and no next step recorded yet: Warm contacts, Validation contacts, The Advisory Board, "
                         "Accelerators and innovation programs, Economic attachés, Jewish communities abroad, Events and meetups, "
                         "A direct approach, Offset.")
        self.assertEqual([row["id"] for row in payload["channels"]], [row["id"] for row in SHARED["channels"]])

    def test_a_plan_names_the_people_and_the_next_step(self):
        made = self.ok("plan", "--write", "--add", "channel=founders_network", "people=Two former colleagues at insurers",
                       "next=Ask each for 20 minutes", "due=2026-12-05")["added"]
        self.assertEqual(made["id"], "P1")
        code, payload = self.run_json("channels", "--lang", "en")
        self.assertEqual((code, codes(payload["findings"])), (0, ["channels_unplanned"]))
        self.assertEqual(payload["channels"][0]["plans"][0]["people"], "Two former colleagues at insurers")
        self.assertEqual(payload["channels"][0]["text"], "The founders' network")
        for argv in (["channel=radio", "people=x"], ["channel=event"], ["people=x"], ["channel=event", "people=x", "due=soon"]):
            self.refused("plan", "--add", *argv)

    def test_every_first_channel_planned_leaves_nothing_to_note(self):
        for row in SHARED["channels"]:
            if row["first"]:
                self.ok("plan", "--write", "--add", "channel=" + row["id"], "people=someone")
        code, payload = self.run_json("channels")
        self.assertEqual((code, payload["findings"]), (0, []))
        self.ok("plan", "--write", "--add", "channel=other", "people=someone")
        self.assertEqual(self.ok("channels")["findings"], [])

    def test_channels_that_are_not_for_first_conversations_are_not_chased(self):
        payload = self.run_json("channels", "--lang", "en")[1]
        note = payload["findings"][1]["text"]
        for name in ("A channel partner", "Inbound", "Another channel"):
            self.assertNotIn(name, note)

    def test_what_was_done_through_each_channel(self):
        acme, bolt = self.add_lead("Acme", "enterprise", "event", "cold"), self.add_lead("Bolt", "sme", "event", "cold")
        self.add_lead("Core", "sme", "offset", "cold")
        self.talk(acme, "2026-11-10")
        self.talk(acme, "2026-11-12")
        self.talk(bolt, "2026-11-12", "channel=attache")
        rows = {row["id"]: row for row in self.run_json("channels", "--lang", "en")[1]["channels"]}
        self.assertEqual((rows["event"]["leads"], rows["event"]["conversations"]), (2, 2))
        self.assertEqual((rows["attache"]["leads"], rows["attache"]["conversations"]), (0, 1))
        self.assertEqual((rows["offset"]["leads"], rows["offset"]["see"]),
                         (1, "The content is in the offset guide of the grants-inkind-support-il skill."))
        self.assertNotIn("see", rows["event"])
        self.assertEqual(rows["event"]["about"], "Events and meetups where the future customers are.")


class OutreachTest(IcpCase):
    def test_the_list_for_the_coming_seven_days(self):
        self.ok("plan", "--write", "--add", "channel=event", "people=The claims forum", "next=Register", "due=2026-12-09")
        self.ok("plan", "--write", "--add", "channel=attache", "people=The attache in New York", "next=Write", "due=2026-12-08")
        self.ok("plan", "--write", "--add", "channel=founders_network", "people=Two former colleagues")
        self.ok("plan", "--write", "--add", "channel=warm_contacts", "people=A cousin at an insurer", "due=2026-12-02")
        acme, bolt, core = self.add_lead(), self.add_lead("Bolt", "sme"), self.add_lead("Core", "sme")
        self.ok("next", "--write", "--lead", acme, "--text", "Send an intro", "--due", "2026-12-03")
        data = self.saved()
        data["leads"][1]["stage"] = "talked"
        data["leads"][2]["stopped"] = {"kind": "deferred", "reason": "timing", "date": "2026-11-20", "at_stage": "listed"}
        from helpers import state
        state.save(self.state, data)
        payload = self.ok("outreach", "--lang", "en")
        self.assertEqual((payload["from"], payload["to"]), ("2026-12-01", "2026-12-08"))
        self.assertEqual([(plan["id"], plan["name"]) for plan in payload["plans"]],
                         [("P3", "The founders' network"), ("P4", "Warm contacts"), ("P2", "Economic attachés")])
        self.assertEqual(payload["leads"], [{"lead": acme, "name": "Acme", "stage": "Lead on the list",
                                             "next_step": {"text": "Send an intro", "due": "2026-12-03"}}])
        self.assertEqual(payload["findings"], [])

    def test_plans_with_no_date_come_in_the_order_they_were_made(self):
        for channel in ("event", "attache"):
            self.ok("plan", "--write", "--add", "channel=" + channel, "people=someone")
        self.assertEqual([plan["id"] for plan in self.ok("outreach")["plans"]], ["P1", "P2"])
        self.assertEqual(self.ok("outreach")["leads"], [])


class ListsTest(IcpCase):
    def test_the_four_topics_of_the_interview(self):
        topics = self.ok("topics", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in topics], ["product", "market", "fit", "profile"])
        self.assertEqual(topics[2], {"id": "fit", "text": "The fit between them", "ask": "What connects the product to this customer's pain?"})

    def test_nothing_from_outside_sources_is_in_the_data(self):
        import json
        text = json.dumps(self.tables, ensure_ascii=False)
        for name in ("YC", "a16z", "Bessemer", "Sequoia", "First Round", "Lenny", "Steve Blank", "Unusual", "Hair on Fire"):
            self.assertNotIn(name, text)


class ReferTest(IcpCase):
    def kept(self):
        return self.saved().get("referrals")

    def test_a_lead_that_gave_a_sign_is_referred_to_a_proof_of_value(self):
        acme, bolt = self.add_lead(), self.add_lead("Bolt", "sme")
        self.talk(bolt, "2026-11-18")
        self.assertIsNone(self.kept())
        self.talk(acme, "2026-11-24", "signs=time,money")
        self.assertEqual(self.kept(), {"icp-friction": {"at": self.TODAY, "items": [{"code": "sign_to_pov", "about": "Acme"}], "since": []}})
        self.talk(bolt, "2026-11-25", "signs=reputation")
        self.assertEqual(self.kept()["icp-friction"]["items"], [{"code": "sign_to_pov", "about": "Acme"},
                                                                {"code": "sign_to_pov", "about": "Bolt"}])

    def test_a_lead_already_in_a_proof_of_value_is_not_referred_again(self):
        acme, bolt = self.add_lead(), self.add_lead("Bolt", "sme")
        self.talk(acme, "2026-11-24", "signs=time")
        self.talk(bolt, "2026-11-25", "signs=money")
        data = self.saved()
        data["leads"][0]["stage"] = "pov"
        state.save(self.state, data)
        self.ok("next", "--write", "--lead", bolt, "--text", "call", "--due", "2026-12-10")
        self.assertEqual(self.kept()["icp-friction"]["items"], [{"code": "sign_to_pov", "about": "Bolt"}])
        data = self.saved()
        data["leads"][1]["stage"] = "deal"
        state.save(self.state, data)
        self.ok("next", "--write", "--lead", bolt, "--text", "call", "--due", "2026-12-11")
        self.assertIsNone(self.kept())

    def test_reading_the_signs_records_nothing(self):
        acme = self.add_lead()
        self.talk(acme, "2026-11-24", "signs=time")
        before = self.saved()
        self.ok("signs")
        self.assertEqual(self.saved(), before)


if __name__ == "__main__":
    unittest.main()
