"""proof-of-value: the fourteen clauses by tier, how a Proof of Value is run, and the brief for the lawyer."""

import unittest

from helpers import SkillWorkspace, codes

MUST = ("scope", "data", "nda", "ip", "exit")
FACTS = ("give=Claims triage on the motor line", "to_whom=Acme Insurance", "start=2026-12-15", "end=2027-02-15",
         "kpi=Triage time from 2 days to 4 hours", "kpi_agreed=yes", "consideration=paid", "champion=Head of Claims",
         "champion_reach=yes", "data_ready=yes", "staff_ready=yes", "business_step=Roll out to the home line")


class PovCase(SkillWorkspace):
    SKILL, PACKAGE = "proof-of-value", "pov_engine"

    def setUp(self):
        super().setUp()
        self.lead = self.add_lead()

    def engage(self, *pairs):
        return self.ok("engagement", "--lead", self.lead, "--write", *pairs)["record"]

    def cover(self, *pairs):
        return self.ok("cover", "--lead", self.lead, "--write", *pairs)["record"]

    def check(self, lang="he"):
        return self.run_json("check", "--lead", self.lead, "--lang", lang)

    def brief(self, lang="he"):
        return self.run_text("brief", "--lead", self.lead, "--lang", lang)


class TablesTest(PovCase):
    def test_fourteen_clauses_in_three_tiers(self):
        clauses = self.ok("clauses", "--lang", "en")["items"]
        self.assertEqual(len(clauses), 14)
        self.assertEqual([sum(1 for row in clauses if row["tier"] == tier) for tier in ("must", "wanted", "jackpot")], [5, 5, 4])
        self.assertEqual(tuple(row["id"] for row in clauses if row["tier"] == "must"), MUST)
        self.assertEqual(clauses[0], {"id": "scope", "tier": "must", "text": "Scope of Work + timeline",
                                      "why": "Prevents the Proof of Value from dragging on or growing beyond the agreed scope."})
        self.assertEqual([row["id"] for row in clauses if row["tier"] == "jackpot"], ["payment", "transition", "testimonial", "referrals"])

    def test_the_tiers_are_named_must_wanted_and_jackpot(self):
        tiers = self.ok("tiers")["items"]
        self.assertEqual([(row["id"], row["text"]) for row in tiers], [("must", "חובה"), ("wanted", "רצוי"), ("jackpot", "ג'קפוט")])
        self.assertEqual(tiers[0]["guide"], "אדום: העוגנים הקריטיים בכל הסכם")
        self.assertEqual(len(self.ok("manage")["items"]), 4)
        self.assertEqual([row["id"] for row in self.ok("risks")["items"]], ["ip", "data", "liability", "exclusivity", "dependence"])

    def test_no_clause_wording_lives_in_the_data(self):
        for clause in self.tables["clauses"]:
            for lang in ("he", "en"):
                self.assertLess(len(clause[lang]), 80, "a clause is named, never worded")
        for word in ("shall", "hereby", "herein", "הצדדים מסכימים", "בזאת"):
            for clause in self.tables["clauses"]:
                self.assertNotIn(word, clause["why_en"] + clause["why_he"])


class CoverTest(PovCase):
    def test_a_clause_nobody_marked_is_open(self):
        code, payload = self.check("en")
        self.assertEqual(code, 1)
        self.assertEqual([(tier["id"], tier["agreed"], tier["of"]) for tier in payload["tiers"]],
                         [("must", 0, 5), ("wanted", 0, 5), ("jackpot", 0, 4)])
        self.assertEqual({row["status"] for tier in payload["tiers"] for row in tier["clauses"]}, {"open"})
        self.assertEqual(codes(payload["findings"])[:6], ["must_open"] * 5 + ["wanted_open"])
        self.assertEqual((payload["lead"], payload["name"]), (self.lead, "Acme"))
        self.assertEqual(payload["tiers"][0]["name"], "Must")
        self.assertEqual(payload["tiers"][2]["use"], "Aim for these in negotiation: even one or two are worth a lot.")

    def test_every_must_clause_that_is_not_agreed_is_asked_about(self):
        self.cover("scope=agreed", "data=discussed", "nda=agreed", "exit=agreed")
        payload = self.check("en")[1]
        asked = [entry for entry in payload["findings"] if entry["code"] == "must_open"]
        self.assertEqual([entry["params"]["clause"] for entry in asked], ["Access to and use of data", "License to use feedback and code (IP)"])
        self.assertEqual(asked[0]["severity"], "ask")
        self.assertEqual(asked[0]["text"], "A must clause that is not agreed yet: Access to and use of data. Defines exactly which data "
                                           "the Proof of Value can touch, who owns it, where it is stored, and what GDPR requires.")
        self.assertEqual(payload["tiers"][0]["agreed"], 3)
        self.assertEqual(payload["tiers"][0]["clauses"][1], {"id": "data", "name": "Access to and use of data", "status": "discussed"})

    def test_a_must_clause_marked_not_relevant_is_questioned(self):
        self.cover(*["%s=agreed" % clause for clause in MUST[:4]], "exit=not_relevant")
        found = self.check()[1]["findings"]
        self.assertEqual(codes(found)[0], "must_waived")
        self.assertEqual(found[0]["severity"], "ask")
        self.assertIn("סעיף חובה סומן כלא רלוונטי: Exit termination", found[0]["text"])
        self.assertNotIn("must_open", codes(found))

    def test_wanted_is_summed_and_a_waived_one_is_left_out(self):
        self.cover(*["%s=agreed" % clause for clause in MUST], "step=agreed", "logo=discussed", "sla=not_relevant")
        found = self.check("en")[1]["findings"]
        wanted = [entry for entry in found if entry["code"] == "wanted_open"]
        self.assertEqual(len(wanted), 1)
        self.assertEqual(wanted[0]["severity"], "note")
        self.assertEqual(wanted[0]["text"], "Wanted clauses that are not agreed yet: Right to use the customer’s logo after success, "
                                            "Official price list with a Design-Partner / first-customer discount, Liability cap.")
        self.cover("logo=agreed", "pricelist=agreed", "liability=agreed")
        self.assertNotIn("wanted_open", codes(self.check()[1]["findings"]))

    def test_a_jackpot_that_was_secured_is_noted(self):
        self.assertNotIn("jackpot_won", codes(self.check()[1]["findings"]))
        self.cover("payment=agreed", "referrals=agreed", "transition=discussed")
        found = self.check("en")[1]["findings"]
        won = [entry for entry in found if entry["code"] == "jackpot_won"]
        self.assertEqual((won[0]["severity"], won[0]["text"]),
                         ("note", "Jackpot clauses that were secured: Payment for the pilot, Warm referrals to potential customers / investors."))
        self.assertEqual(self.check()[1]["tiers"][2]["agreed"], 2)

    def test_marks_are_checked(self):
        self.refused("cover", "--lead", self.lead, "scope=signed")
        self.refused("cover", "--lead", self.lead, "price=agreed")
        self.refused("cover", "--lead", "L9", "scope=agreed")
        self.assertEqual(self.cover("scope=agreed"), {"scope": "agreed"})
        self.assertEqual(self.cover("scope=discussed", "nda=agreed"), {"scope": "discussed", "nda": "agreed"})


class ManageTest(PovCase):
    def all_agreed(self):
        self.cover(*["%s=agreed" % clause["id"] for clause in self.tables["clauses"]])

    def asks(self):
        return codes(self.check()[1]["findings"], "ask")

    def test_a_proof_of_value_that_is_fully_set_asks_nothing(self):
        self.all_agreed()
        self.engage(*FACTS)
        code, payload = self.check("en")
        self.assertEqual((code, codes(payload["findings"])), (0, ["jackpot_won"]))
        self.assertEqual([(row["id"], row["done"]) for row in payload["manage"]],
                         [("kpi", True), ("champion", True), ("ready", True), ("closing", False)])
        self.assertEqual(payload["manage"][0]["phase"], "Before")
        self.assertEqual(payload["manage"][3]["phase"], "After")

    def test_an_empty_engagement_asks_about_everything(self):
        self.all_agreed()
        self.assertEqual(self.asks(), ["no_scope", "no_kpi", "no_end", "no_consideration", "no_champion", "data_not_ready",
                                       "staff_not_ready", "no_business_step"])

    def test_each_gap_is_asked_about_on_its_own(self):
        self.all_agreed()
        cases = {"kpi_agreed=no": ["kpi_not_agreed"], "champion_reach=no": ["champion_cannot_reach"], "data_ready=no": ["data_not_ready"],
                 "staff_ready=no": ["staff_not_ready"]}
        for pair, expected in cases.items():
            self.engage(*FACTS)
            self.engage(pair)
            self.assertEqual(self.asks(), expected, pair)
        self.engage(*FACTS)
        found = self.check("en")[1]["findings"]
        self.assertEqual(codes(found, "ask"), [])
        self.engage("kpi_agreed=no")
        text = [entry["text"] for entry in self.check("en")[1]["findings"] if entry["code"] == "kpi_not_agreed"][0]
        self.assertEqual(text, "The success measure is recorded and not yet agreed with the customer: Triage time from 2 days to 4 hours. "
                               "When is it settled with them?")

    def test_readiness_needs_both_the_data_and_the_team_member(self):
        self.engage(*FACTS)
        self.engage("staff_ready=no")
        self.assertFalse(self.check()[1]["manage"][2]["done"])
        self.engage("staff_ready=yes", "data_ready=no")
        self.assertFalse(self.check()[1]["manage"][2]["done"])

    def test_free_or_symbolic_needs_a_named_return_and_points_to_pricing(self):
        self.all_agreed()
        for kind, name in (("free", "Free"), ("symbolic", "A symbolic price")):
            self.engage(*FACTS, "returns=")
            self.engage("consideration=" + kind)
            code, payload = self.check("en")
            self.assertEqual(code, 1, kind)
            self.assertEqual(codes(payload["findings"]), ["jackpot_won", "free_without_return", "free_conditions"])
            self.assertEqual(payload["findings"][1]["severity"], "ask")
            self.assertIn("The consideration is %s, and nothing is recorded as coming back" % name, payload["findings"][1]["text"])
            self.assertEqual(payload["findings"][2]["severity"], "note")
            self.assertIn("pricing-pincer", payload["findings"][2]["text"])
            self.engage("returns=A logo and a joint case study")
            code, payload = self.check("en")
            self.assertEqual((code, codes(payload["findings"])), (0, ["jackpot_won", "free_conditions"]))
        self.engage("consideration=paid")
        self.assertEqual(codes(self.check()[1]["findings"]), ["jackpot_won"])

    def test_after_the_end_date_the_closing_meeting_is_asked_about(self):
        self.all_agreed()
        self.engage(*FACTS)
        self.engage("end=2026-11-30")
        code, payload = self.check("en")
        self.assertEqual((code, codes(payload["findings"], "ask")), (1, ["ended_without_closing"]))
        self.assertIn("The Proof of Value ended on 2026-11-30.", payload["findings"][-1]["text"])
        self.engage("end=" + self.TODAY)
        self.assertEqual(self.asks(), [], "the last day is not after the end")
        self.engage("end=2026-11-30", "closed=yes")
        code, payload = self.check()
        self.assertEqual((code, payload["manage"][3]["done"]), (0, True))

    def test_the_engagement_is_checked_as_it_is_recorded(self):
        for pair in ("end=soon", "consideration=barter", "kpi_agreed=maybe", "aims=price", "mood=good"):
            self.refused("engagement", "--lead", self.lead, pair)
        self.assertEqual(self.engage("aims=payment,logo")["aims"], ["payment", "logo"])

    def test_a_lead_beyond_scope_is_noted(self):
        self.ok("lead", "--write", "--id", self.lead, "beyond=defense")
        self.assertEqual(self.check()[1]["findings"][0]["code"], "beyond_scope")


class BriefTest(PovCase):
    def test_an_empty_brief_says_what_is_not_set_and_asks(self):
        code, out, _ = self.brief("en")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("# A brief for the venture's lawyer: Acme\n\nThis is a business brief prepared by the venture. "
                                       "It is not legal advice, and it holds no contract wording. The authority on contracts and law is "
                                       "the venture's lawyer.\n\n## The deal\n\n- What is given: not set yet\n- To whom: not set yet\n"
                                       "- Start: not set yet\n- End: not set yet\n- Consideration: not set yet\n"
                                       "- What the venture gets back: not set yet\n- The success measure: not set yet\n"
                                       "- The business step after the measures are met: not set yet\n\n"
                                       "## What the agreement must hold, from the business side\n\n"
                                       "| Clause | Why it matters to the business | Status with the customer |\n| --- | --- | --- |\n"
                                       "| Scope of Work + timeline | Prevents the Proof of Value from dragging on"))
        self.assertEqual(out.count("| Not raised yet |"), 14)
        self.assertIn("- Intellectual property. Who owns what is built and learned in the Proof of Value, and which license to use "
                      "does the customer get? What is known: nothing recorded yet.\n", out)
        self.assertTrue(out.endswith("## Flexibility\n\n- The venture is willing to give up: not set yet\n"
                                     "- The venture does not give up: not set yet\n\n## Open questions for the lawyer\n\nnothing recorded yet.\n"))

    def test_a_full_brief(self):
        self.cover("scope=agreed", "data=discussed", "nda=agreed", "ip=agreed", "exit=agreed", "payment=agreed", "logo=discussed")
        self.engage(*FACTS, "returns=A logo", "aims=logo,transition", "flex_yes=The discount", "flex_no=Ownership of the model",
                    "risk_ip=They asked to own the tuned model", "lawyer_questions=Can the NDA be mutual?")
        code, out, _ = self.brief("en")
        self.assertEqual(code, 1, "one must clause is still open")
        self.assertIn("- What is given: Claims triage on the motor line\n- To whom: Acme Insurance\n- Start: 2026-12-15\n"
                      "- End: 2027-02-15\n- Consideration: Paid\n- What the venture gets back: A logo\n", out)
        self.assertIn("| Access to and use of data | Defines exactly which data the Proof of Value can touch, who owns it, "
                      "where it is stored, and what GDPR requires. | Raised, not yet agreed |\n", out)
        self.assertIn("| Right to use the customer’s logo after success | Wanted | Adds credibility with investors and with further "
                      "customers. | Raised, not yet agreed. The venture aims for this |\n", out)
        self.assertIn("| Automatic transition to a commercial agreement | Jackpot | Shortens the time from the Proof of Value to recurring "
                      "revenue. | Not raised yet. The venture aims for this |\n", out)
        self.assertIn("| Payment for the pilot | Jackpot | ", out)
        self.assertIn("What is known: They asked to own the tuned model\n", out)
        self.assertIn("- The venture is willing to give up: The discount\n- The venture does not give up: Ownership of the model\n", out)
        self.assertTrue(out.endswith("## Open questions for the lawyer\n\nCan the NDA be mutual?\n"))
        self.cover("data=agreed")
        self.assertEqual(self.brief()[0], 0)

    def test_the_brief_asks_for_the_business_line(self):
        self.cover(*["%s=agreed" % clause["id"] for clause in self.tables["clauses"]])
        self.engage(*FACTS)
        target = self.folder + "/brief.md"
        code, payload = self.run_json("brief", "--lead", self.lead, "--out", target, "--lang", "en")
        self.assertEqual((code, codes(payload["findings"], "ask")), (1, ["brief_no_limits"]))
        self.assertEqual(payload["findings"][-1]["text"],
                         "What are you not willing to give up? The lawyer needs the business line before drafting.")
        self.engage("flex_no=Ownership of the model")
        self.assertEqual(self.run_json("brief", "--lead", self.lead, "--out", target)[0], 0)
        with open(target, encoding="utf-8") as handle:
            hebrew = handle.read()
        self.assertTrue(hebrew.startswith("# דף הנחיות לעורך הדין: Acme\n\nזה דף עסקי שהכין המיזם. הוא אינו ייעוץ משפטי, ואין בו ניסוח של סעיפים."))
        self.assertIn("| Scope of Work + לוחות זמנים | מונע התארכות של הוכחת הערך וחריגה מההיקף שסוכם מראש. | סוכם |", hebrew)
        self.assertIn("- התמורה: בתשלום\n", hebrew)

    def test_the_brief_holds_no_contract_wording(self):
        self.engage(*FACTS)
        for lang in ("he", "en"):
            out = self.brief(lang)[1]
            for word in ("shall", "hereby", "herein", "whereas", "הצדדים מסכימים", "בזאת", "הואיל"):
                self.assertNotIn(word, out)

    def test_usage(self):
        for command in ("check", "brief", "engagement", "cover"):
            self.assertTrue(self.refused(command).startswith("usage: pov"), command)
        self.refused("check", "--lead", "L9")


class ReferTest(PovCase):
    def items(self):
        return self.saved().get("referrals", {}).get("proof-of-value", {}).get("items")

    def test_a_champion_who_cannot_reach_the_money_is_referred(self):
        self.assertNotIn("referrals", self.saved())
        self.engage(*FACTS)
        self.assertNotIn("referrals", self.saved())
        self.engage("champion_reach=no")
        self.assertEqual(self.saved()["referrals"], {"proof-of-value": {"at": self.TODAY, "items": [
            {"code": "champion_cannot_reach", "about": "Acme"}], "since": []}})

    def test_every_lead_with_a_proof_of_value_is_looked_at_and_no_other(self):
        self.engage(*FACTS)
        self.engage("champion_reach=no")
        other = self.add_lead("Bolt", "sme")
        self.assertEqual(self.items(), [{"code": "champion_cannot_reach", "about": "Acme"}])
        self.ok("engagement", "--lead", other, "--write", "champion=The owner")
        self.assertEqual(self.items(), [{"code": "champion_cannot_reach", "about": "Acme"},
                                        {"code": "champion_cannot_reach", "about": "Bolt"}])
        self.engage("champion_reach=yes")
        self.assertEqual(self.items(), [{"code": "champion_cannot_reach", "about": "Bolt"}])
        self.ok("engagement", "--lead", other, "--write", "champion_reach=yes")
        self.assertIsNone(self.items())


if __name__ == "__main__":
    unittest.main()
