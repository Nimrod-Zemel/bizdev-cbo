"""indirect-gtm: the readiness gate, the kind of partner, the scorecard, the agreement by tier, the trial and the channel."""

import copy
import unittest

from helpers import SHARED, SkillWorkspace, codes

READY = ("own_deals=2", "case_study=yes", "cycle=yes", "price_list=yes", "installs=yes")
ASSETS = ("playbook", "faq", "battle_cards", "marketing", "demo_kit", "engineering", "pricing", "proof", "training")
MUST = ("territory", "exclusivity", "targets", "termination", "term", "reporting", "price", "ip")
CHECKED = ("catalog=ok", "customers=ok", "team=ok", "track=ok", "invest=ok", "support=ok", "substitutes=no", "margin_matches=yes",
           "cuts_services=no", "ref_active=yes", "ref_left=yes", "type=distributor")


class IndirectCase(SkillWorkspace):
    SKILL, PACKAGE = "indirect-gtm", "indirect_engine"

    def ready(self, *pairs):
        return self.ok("ready", "--write", *pairs)["record"]

    def case(self, *pairs):
        return self.ok("case", "--write", *pairs)["record"]

    def kit(self, *pairs):
        return self.ok("kit", "--write", *pairs)["record"]

    def partner(self, *pairs, name="Nordic"):
        return self.ok("partner", "--write", "--add", "name=" + name, *pairs)["added"]["id"]

    def change(self, partner, *pairs):
        return self.ok("partner", "--write", "--id", partner, *pairs)["changed"]

    def view(self, command, partner=None, lang="en", today=None):
        argv = [command, "--lang", lang] + (["--partner", partner] if partner else []) + (["--today", today] if today else [])
        return self.run_json(*argv)

    def found(self, command, partner=None, severity=None, **options):
        return codes(self.view(command, partner, **options)[1]["findings"], severity)

    def text(self, command, code, partner=None, lang="en", today=None):
        return [entry["text"] for entry in self.view(command, partner, lang, today)[1]["findings"] if entry["code"] == code][0]


class TablesTest(IndirectCase):
    def test_the_lists_of_the_guide(self):
        sizes = {"compare": 8, "types": 5, "claims": 5, "compliance": 4, "exclusivity": 3, "clauses": 20, "incentives": 5,
                 "assets": 9, "mechanisms": 6, "mistakes": 9, "cheatsheet": 12}
        for command, size in sizes.items():
            self.assertEqual(len(self.ok(command)["items"]), size, command)
        clauses = self.ok("clauses", "--lang", "en")["items"]
        self.assertEqual([sum(1 for row in clauses if row["tier"] == tier) for tier in ("must", "wanted", "jackpot")], [8, 7, 5])
        self.assertEqual(tuple(row["id"] for row in clauses if row["tier"] == "must"), MUST)
        self.assertEqual(clauses[1], {"id": "exclusivity", "tier": "must", "text": "Exclusivity conditional on targets",
                                      "why": "Exclusivity without a target is a free option on your market"})
        self.assertEqual(self.ok("clauses")["items"][1]["text"], "בלעדיות מותנית ביעדים")
        types = self.ok("types", "--lang", "en")["items"]
        self.assertEqual([(row["id"], row["signs"], row["broker"]) for row in types],
                         [("distributor", "partner", False), ("reseller", "partner", False), ("agent", "venture", True),
                          ("finder", "venture", True), ("integrator", "partner", False)])
        self.assertEqual(types[2]["earns"], "A commission on the deal")
        self.assertEqual(tuple(row["id"] for row in self.ok("assets")["items"]), ASSETS)

    def test_no_clause_wording_lives_in_the_data(self):
        for clause in self.tables["clauses"]:
            for lang in ("he", "en"):
                self.assertLess(len(clause[lang]), 80, "a clause is named, never worded")
            for word in ("shall", "hereby", "herein", "הצדדים מסכימים", "בזאת"):
                self.assertNotIn(word, clause["why_en"] + clause["why_he"])

    def test_usage(self):
        for command in ("qualify", "cover", "agreement", "brief", "trial", "report", "channel"):
            self.assertTrue(self.refused(command).startswith("usage: indirect"), command)
        self.assertIn("no record with the id", self.refused("qualify", "--partner", "P9"))

    def test_the_conditions_in_the_tables_are_checked(self):
        problems = self.engine.data_problems
        self.assertEqual(problems(self.tables, SHARED, {}), [])
        broken = copy.deepcopy(self.tables)
        broken["gate"][0]["when"] = [{"path": "own_deals", "op": "gte"}]
        broken["fits"][1]["when"][0]["op"] = "about"
        broken["misfits"][2]["when"] = [{"op": "exists"}]
        self.assertEqual(problems(broken, SHARED, {}), ["row sold in gate compares with nothing", "row component in fits has a broken condition",
                                                         "row avoiding_sales in misfits has a broken condition"])


class GateTest(IndirectCase):
    def open_gate(self):
        self.ready(*READY)
        self.kit(*["%s=ready" % asset for asset in ASSETS])

    def test_a_new_venture_meets_a_closed_gate(self):
        code, payload = self.view("gate")
        self.assertEqual((code, payload["open"]), (1, False))
        self.assertEqual([(row["id"], row["holds"]) for row in payload["items"]],
                         [("sold", False), ("case_study", False), ("cycle", False), ("price_list", False), ("installs", False), ("kit", False)])
        self.assertEqual(payload["items"][0]["text"], "I closed at least 2 to 3 deals or paid pilots myself.")
        self.assertEqual(codes(payload["findings"]), ["gate_closed", "kit_incomplete"])
        self.assertEqual([entry["severity"] for entry in payload["findings"]], ["ask", "note"])
        self.assertTrue(payload["findings"][0]["text"].startswith(
            "The gate is closed. Missing: I closed at least 2 to 3 deals or paid pilots myself, I have one written case study, "))
        self.assertTrue(payload["findings"][0]["text"].endswith(
            "The Enablement Kit is ready (Module 6). By the guide all the items are needed, not most of them: what the founder "
            "could not sell, a distributor will not sell. What will it take to complete each?"))
        self.assertEqual({row["status"] for row in payload["kit"]}, {"missing"})
        self.assertEqual((payload["kit"][0]["id"], payload["kit"][0]["name"]), ("playbook", "Sales Playbook"))
        self.assertEqual(len(payload["kit_rules"]), 3)
        self.assertTrue(payload["kit_test"].startswith("A new salesperson at the distributor gets the kit and two hours of training."))
        self.assertEqual([row["id"] for row in payload["timing"]], ["early", "window", "late"])
        self.assertIn("השער סגור. חסר: סגרתי בעצמי לפחות 2 עד 3 עסקאות או פיילוטים בתשלום, ", self.text("gate", "gate_closed", lang="he"))

    def test_the_gate_opens_when_all_six_hold(self):
        self.open_gate()
        code, payload = self.view("gate")
        self.assertEqual((code, payload["open"], codes(payload["findings"])), (0, True, ["gate_open"]))
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]), ("note", "The gate is open: all six items hold."))
        self.assertTrue(all(row["holds"] for row in payload["items"]))

    def test_every_item_is_needed_not_most_of_them(self):
        self.open_gate()
        for item, breaking, mending in (("sold", "own_deals=1", "own_deals=2"), ("case_study", "case_study=no", "case_study=yes"),
                                        ("cycle", "cycle=no", "cycle=yes"), ("price_list", "price_list=no", "price_list=yes"),
                                        ("installs", "installs=no", "installs=yes")):
            self.ready(breaking)
            code, payload = self.view("gate")
            self.assertEqual((code, payload["open"]), (1, False), item)
            self.assertEqual([row["id"] for row in payload["items"] if not row["holds"]], [item])
            self.assertEqual(codes(payload["findings"]), ["gate_closed"])
            self.ready(mending)
            self.assertTrue(self.view("gate")[1]["open"], item)

    def test_the_kit_is_ready_when_no_asset_is_missing(self):
        self.open_gate()
        self.kit("battle_cards=not_relevant", "training=missing")
        payload = self.view("gate")[1]
        self.assertEqual(([row["id"] for row in payload["items"] if not row["holds"]], codes(payload["findings"])),
                         (["kit"], ["gate_closed", "kit_incomplete"]))
        self.assertEqual(payload["findings"][0]["text"],
                         "The gate is closed. Missing: The Enablement Kit is ready (Module 6). By the guide all the items are "
                         "needed, not most of them: what the founder could not sell, a distributor will not sell. What will it take "
                         "to complete each?")
        self.assertEqual(payload["findings"][1]["text"], "Assets missing from the Enablement Kit: A training program.")
        self.assertEqual([row["status"] for row in payload["kit"]][2], "not_relevant")
        self.kit("training=ready")
        self.assertTrue(self.view("gate")[1]["open"])
        for pair in ("slides=ready", "playbook=done"):
            self.refused("kit", pair)

    def test_a_direct_team_in_the_territory_is_the_late_side_of_the_window(self):
        self.open_gate()
        self.ready("direct_team=no")
        self.assertNotIn("window_passing", self.found("gate"))
        self.ready("direct_team=yes")
        entry = self.view("gate")[1]["findings"][1]
        self.assertEqual((entry["code"], entry["severity"]), ("window_passing", "note"))
        self.assertTrue(entry["text"].startswith("A direct sales team already runs in the territory."))

    def test_the_defense_notes_are_shown_to_a_defense_venture(self):
        self.case("defense=no")
        self.assertNotIn("defense_note", self.found("gate"))
        self.case("defense=yes")
        notes = [entry for entry in self.view("gate")[1]["findings"] if entry["code"] == "defense_note"]
        self.assertEqual([entry["severity"] for entry in notes], ["note", "note"])
        self.assertTrue(notes[0]["text"].startswith("Defense: The strongest case study is proven operational use"))
        self.assertTrue(notes[1]["text"].startswith("Defense: Prepare two versions of the engineering material"))
        self.assertTrue(self.text("gate", "defense_note", lang="he").startswith("דיפנס: ה-Case Study החזק ביותר"))


class FitTest(IndirectCase):
    def test_indirect_needs_a_reason_a_list_of_named_accounts_and_three_answers(self):
        code, payload = self.view("fit")
        self.assertEqual((code, codes(payload["findings"], "ask")), (1, ["no_reason_for_indirect", "no_named_accounts", "type_questions_open"]))
        self.assertEqual((payload["reasons"], payload["against"], payload["named_accounts"]), ([], [], []))
        self.assertEqual([row["id"] for row in payload["candidates"]], ["distributor", "reseller", "agent", "finder", "integrator"])
        self.assertEqual(payload["questions"][0], {"id": "collects", "ask": "Who carries the risk of collecting from the customer?", "answer": None})
        self.assertEqual(payload["findings"][2]["text"],
                         "Questions that decide the kind of partner and are not answered yet: Who carries the risk of collecting "
                         "from the customer?, Who is responsible for installation and support after the sale?, With whom does the "
                         "customer want a contract: a local entity or you?")

    def test_each_of_the_four_reasons_is_enough(self):
        for reason in ("only_approved", "component", "local_needs", "small_deals"):
            self.case(reason + "=yes")
            payload = self.view("fit")[1]
            self.assertNotIn("no_reason_for_indirect", codes(payload["findings"]), reason)
            self.assertEqual(len(payload["reasons"]), 1)
            self.case(reason + "=no")
            self.assertIn("no_reason_for_indirect", self.found("fit"), reason)
        self.case("component=yes", "small_deals=yes")
        self.assertEqual(self.view("fit")[1]["reasons"],
                         ["The product is a component inside a wider solution that someone else sells and installs.",
                          "The deal is too small to justify a direct salesperson in the territory."])

    def test_what_speaks_against_going_indirect(self):
        self.assertNotIn("indirect_misfit", self.found("fit"))
        self.ready("own_deals=2")
        self.assertNotIn("indirect_misfit", self.found("fit"))
        self.ready("own_deals=1")
        self.case("avoiding_sales=yes", "market_education=no")
        code, payload = self.view("fit")
        self.assertEqual(len(payload["against"]), 2)
        entry = [row for row in payload["findings"] if row["code"] == "indirect_misfit"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("ask", "By the guide indirect selling is wrong here: You have not sold the product yourselves yet. What the "
                                 "founder could not sell, a distributor will not sell, You are looking for a way to avoid building a "
                                 "sales capability. The channel enlarges an existing capability, it does not replace it. What changes "
                                 "before you approach a partner?"))
        self.ready("own_deals=3")
        self.case("avoiding_sales=no", "market_education=yes")
        self.assertEqual(self.view("fit")[1]["against"],
                         ["The sale requires deep market education. Distributors fill demand, they do not create a category."])

    def test_named_accounts_stay_with_the_founders(self):
        self.case("named_accounts=Acme, Bolt")
        payload = self.view("fit")[1]
        self.assertEqual(payload["named_accounts"], ["Acme", "Bolt"])
        self.assertNotIn("no_named_accounts", codes(payload["findings"]))

    def test_three_questions_decide_the_kind_of_partner(self):
        self.case("collects=partner")
        payload = self.view("fit")[1]
        self.assertEqual([row["id"] for row in payload["candidates"]], ["distributor", "reseller", "integrator"])
        self.assertNotIn("type_candidates", codes(payload["findings"]))
        self.assertTrue(self.text("fit", "type_questions_open").startswith(
            "Questions that decide the kind of partner and are not answered yet: Who is responsible for installation"))
        self.case("supports=partner", "signs=partner")
        payload = self.view("fit")[1]
        self.assertEqual(payload["questions"][2]["answer"], "partner")
        entry = [row for row in payload["findings"] if row["code"] == "type_candidates"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", "The kinds that fit the three answers: Distributor, Reseller / VAR, Integrator (SI) / Prime."))
        self.assertNotIn("type_questions_open", codes(payload["findings"]))
        self.case("collects=venture", "supports=venture", "signs=venture")
        self.assertEqual([row["id"] for row in self.view("fit")[1]["candidates"]], ["agent", "finder"])
        self.assertEqual(self.view("fit")[1]["candidates"][0]["text"], "Agent / Rep")
        self.refused("case", "signs=nobody")

    def test_answers_that_fit_no_kind_are_asked_about(self):
        self.case("collects=partner", "supports=partner", "signs=venture")
        code, payload = self.view("fit")
        self.assertEqual(payload["candidates"], [])
        entry = [row for row in payload["findings"] if row["code"] == "type_answers_conflict"][0]
        self.assertEqual(entry["severity"], "ask")
        self.assertTrue(entry["text"].startswith("The three answers fit none of the guide's five kinds."))
        self.assertNotIn("type_candidates", codes(payload["findings"]))
        self.case("supports=venture")
        self.assertEqual(self.view("fit")[1]["candidates"], [])

    def test_the_defense_notes_on_the_choice(self):
        self.case("defense=yes")
        notes = [entry["text"] for entry in self.view("fit")[1]["findings"] if entry["code"] == "defense_note"]
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[0].startswith("Defense: In most countries there is no real choice."))
        self.assertTrue(notes[1].startswith("Defense: Three more routes worth mapping."))


class QualifyTest(IndirectCase):
    def test_a_new_partner_is_asked_about_from_every_side(self):
        partner = self.partner()
        code, payload = self.view("qualify", partner)
        self.assertEqual((code, payload["partner"], payload["name"], payload["red"], payload["claims"], payload["decision"]),
                         (1, partner, "Nordic", 0, [], None))
        self.assertEqual(codes(payload["findings"]), ["criteria_unchecked", "cannibal_untested", "references_missing", "type_unknown"])
        self.assertEqual({entry["severity"] for entry in payload["findings"]}, {"ask"})
        self.assertEqual(payload["findings"][0]["text"],
                         "Criteria not checked yet at Nordic: The product catalog, The customer base, The team, Track record, "
                         "Willingness to invest, Support capability. What is known about each?")
        self.assertEqual(payload["findings"][1]["text"],
                         "The cannibalization test of Nordic is still open on: Substitute, Margin, Services. What does their catalog show?")
        self.assertEqual(payload["scorecard"][0], {"id": "catalog", "text": "The product catalog", "mark": None,
                                                   "check": "Which products they sell today, and which of them complement yours",
                                                   "flag": "A competing or substitute product that brings them significant revenue"})
        self.assertEqual(payload["catalog_test"][1], {"id": "margin", "field": "margin_matches", "text": "Margin", "answer": None,
                                                      "ask": "Do they earn on a deal with you at least as much as on the alternative in the catalog?"})

    def test_a_partner_with_nothing_open_asks_nothing(self):
        partner = self.partner(*CHECKED)
        code, payload = self.view("qualify", partner)
        self.assertEqual((code, payload["findings"]), (0, []))
        self.assertEqual([row["mark"] for row in payload["scorecard"]], ["ok"] * 6)
        self.assertEqual([row["answer"] for row in payload["catalog_test"]], [False, True, False])

    def test_a_red_flag_is_asked_about_and_never_scored(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "catalog=red", "invest=red")
        code, payload = self.view("qualify", partner)
        self.assertEqual((code, payload["red"], codes(payload["findings"])), (1, 2, ["criterion_red", "criterion_red"]))
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "A red flag at Nordic, The product catalog: A competing or substitute product that brings them "
                                 "significant revenue. What did you see, and what does it change in the decision?"))
        self.assertIn("דגל אדום אצל Nordic, מוכנות להשקיע: רוצה בלעדיות לפני שהשקיע שעה.",
                      self.view("qualify", partner, "he")[1]["findings"][1]["text"])
        self.assertNotIn("score", payload)
        self.assertNotIn("verdict", payload)
        self.refused("partner", "--id", partner, "catalog=maybe")

    def test_the_partner_will_bury_a_product_that_moves_their_cheese(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "substitutes=yes")
        self.assertEqual(self.found("qualify", partner), [])
        self.change(partner, "margin_matches=no")
        self.assertEqual(self.found("qualify", partner), ["buries_as_substitute"])
        self.assertTrue(self.text("qualify", "buries_as_substitute", partner).startswith(
            "A customer who buys you stops buying something else from Nordic, and the margin does not make up for it."))
        self.change(partner, "substitutes=no", "cuts_services=yes")
        self.assertEqual(self.found("qualify", partner), ["buries_for_services"])
        self.assertTrue(self.text("qualify", "buries_for_services", partner).startswith(
            "Your product makes redundant service hours that Nordic bills for today"))
        self.change(partner, "margin_matches=yes", "pulls_sales=yes")
        entry = self.view("qualify", partner)[1]["findings"]
        self.assertEqual([(row["code"], row["severity"]) for row in entry], [("pulls_sales", "note")])
        self.change(partner, "pulls_sales=no")
        self.assertEqual(self.found("qualify", partner), [])

    def test_an_unanswered_margin_question_does_not_clear_the_test(self):
        partner = self.partner("substitutes=yes", "cuts_services=yes")
        found = self.found("qualify", partner)
        self.assertEqual([code for code in found if code.startswith("buries") or code == "cannibal_untested"],
                         ["cannibal_untested", "buries_as_substitute", "buries_for_services"])
        self.assertEqual(self.text("qualify", "cannibal_untested", partner),
                         "The cannibalization test of Nordic is still open on: Margin. What does their catalog show?")

    def test_two_reference_calls_one_with_a_vendor_who_left(self):
        partner = self.partner(*CHECKED)
        for pairs in (["ref_left=no"], ["ref_left=yes", "ref_active=no"]):
            self.change(partner, *pairs)
            self.assertEqual(self.found("qualify", partner), ["references_missing"])
        self.assertTrue(self.text("qualify", "references_missing", partner).startswith(
            "Two reference calls on Nordic have not taken place yet: one active vendor, and one vendor who left them."))
        self.change(partner, "ref_active=yes")
        self.assertEqual(self.found("qualify", partner), [])

    def test_the_size_of_the_partner(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "size=too_big")
        self.assertEqual(self.text("qualify", "partner_too_big", partner),
                         "The partner Nordic is marked as too big: you are line 400 in the catalog. Who specifically will sell you there?")
        self.change(partner, "size=too_small")
        self.assertEqual(self.found("qualify", partner), ["partner_too_small"])
        self.change(partner, "size=right")
        self.assertEqual(self.found("qualify", partner), [])

    def test_an_agent_shows_one_concrete_meeting_before_any_contract(self):
        partner = self.partner(*CHECKED)
        for kind in ("agent", "finder"):
            self.change(partner, "type=" + kind)
            code, payload = self.view("qualify", partner)
            self.assertEqual(codes(payload["findings"]), ["no_proof_meeting", "public_deals_unknown"], kind)
            self.assertEqual(len(payload["claims"]), 5)
        self.assertEqual(payload["claims"][0], {"id": "knows_everyone", "says": '"I know everyone there"',
                                                "check": "Whether the acquaintance is current and with decision makers",
                                                "move": "Ask for one concrete meeting with a defined party within 30 days, before any contract"})
        self.assertTrue(self.text("qualify", "no_proof_meeting", partner).startswith(
            "No concrete meeting with a defined party has been set through Nordic yet."))
        self.change(partner, "meeting_set=no", "public_deals=no")
        self.assertEqual(self.found("qualify", partner), ["no_proof_meeting"])
        self.change(partner, "meeting_set=yes")
        self.assertEqual(self.found("qualify", partner), [])
        self.change(partner, "type=reseller", "meeting_set=no")
        self.assertEqual(self.found("qualify", partner), [])

    def test_an_open_retainer_and_double_pay(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "retainer=bounded", "also_advisor=no")
        self.assertEqual(self.found("qualify", partner), [])
        self.change(partner, "retainer=open", "also_advisor=yes")
        self.assertEqual(self.found("qualify", partner), ["open_retainer", "paid_twice"])
        self.assertTrue(self.text("qualify", "open_retainer", partner).startswith("Nordic asks for an open retainer."))
        self.assertTrue(self.text("qualify", "paid_twice", partner).startswith("Nordic is also an advisor paid in equity."))
        self.change(partner, "retainer=none")
        self.assertEqual(self.found("qualify", partner), ["paid_twice"])

    def test_commissions_on_deals_with_public_bodies(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "type=agent", "meeting_set=yes", "public_deals=yes")
        self.assertEqual(self.text("qualify", "compliance_open", partner),
                         "Deals with public bodies through Nordic. Of the guide's four compliance rules, these do not hold yet: "
                         "A commission proportional to the work, Payment only to the agent's business account in the country where "
                         "they operate, A basic background check before signing, An anti-bribery clause in the agreement. Who "
                         "completes each, and when?")
        self.change(partner, "commission_proportional=yes", "pays_local_account=yes", "background_checked=no", "anti_bribery=yes")
        self.assertIn("these do not hold yet: A basic background check before signing. Who", self.text("qualify", "compliance_open", partner))
        self.change(partner, "background_checked=yes")
        self.assertEqual(self.found("qualify", partner), [])
        self.change(partner, "background_checked=no", "public_deals=no")
        self.assertEqual(self.found("qualify", partner), [])
        self.change(partner, "public_deals=yes", "type=distributor")
        self.assertEqual(self.found("qualify", partner), [])

    def test_payment_in_a_third_country_stops(self):
        partner = self.partner(*CHECKED)
        for field, start in (("third_country", "Nordic asked for payment in a third country."),
                             ("unusual_commission", "The commission of Nordic is unusually high.")):
            self.change(partner, field + "=yes")
            code, payload = self.view("qualify", partner)
            self.assertEqual((code, payload["status"], [entry["severity"] for entry in payload["findings"]]), (2, "stop", ["stop"]))
            self.assertEqual(payload["findings"][0]["text"], start + " By the guide you stop and consult the venture's lawyer.")
            self.change(partner, field + "=no")
            self.assertEqual(self.view("qualify", partner)[0], 0)

    def test_the_decision_is_the_founders(self):
        partner = self.partner(*CHECKED)
        self.change(partner, "catalog=red", "decision=trial")
        payload = self.view("qualify", partner)[1]
        self.assertEqual((payload["decision"], payload["red"]), ("trial", 1))
        self.refused("partner", "--id", partner, "decision=maybe")
        self.case("defense=yes")
        self.assertTrue(self.text("qualify", "defense_note", partner).startswith("Defense: The network of a former senior officer ages fast."))


class AgreementTest(IndirectCase):
    def cover(self, partner, *pairs):
        return self.ok("cover", "--partner", partner, "--write", *pairs)["record"]

    def test_a_clause_nobody_marked_is_open(self):
        partner = self.partner()
        code, payload = self.view("agreement", partner)
        self.assertEqual((code, payload["partner"], payload["name"], payload["exclusivity"]), (1, partner, "Nordic", None))
        self.assertEqual([(tier["id"], tier["agreed"], tier["of"]) for tier in payload["tiers"]],
                         [("must", 0, 8), ("wanted", 0, 7), ("jackpot", 0, 5)])
        self.assertEqual((payload["tiers"][0]["name"], payload["tiers"][0]["guide"], payload["tiers"][0]["use"]),
                         ("Must", "Red: the critical anchors", "They have to be in the agreement."))
        self.assertEqual(payload["tiers"][2]["clauses"][0], {"id": "purchase", "status": "open",
                                                              "name": "A minimum purchase commitment or a purchase of demo units"})
        self.assertEqual(codes(payload["findings"]), ["must_open"] * 8 + ["wanted_open"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "A must clause not agreed yet with Nordic: A defined territory and segment. Prevents locking markets "
                                 "the distributor does not really cover. What is missing to agree on it?"))
        self.assertEqual(payload["findings"][8]["severity"], "note")
        self.assertTrue(payload["findings"][8]["text"].startswith(
            "Wanted clauses not agreed yet with Nordic: A tiered margin (upside), Deal Registration, "))
        self.assertEqual([row["id"] for row in payload["bounds"]], ["territory", "term", "accounts"])

    def test_every_must_clause_is_asked_about_until_it_is_agreed(self):
        partner = self.partner()
        self.assertEqual(self.cover(partner, "territory=agreed", "exclusivity=discussed", "ip=not_relevant"),
                         {"territory": "agreed", "exclusivity": "discussed", "ip": "not_relevant"})
        payload = self.view("agreement", partner)[1]
        asked = [entry for entry in payload["findings"] if entry["severity"] == "ask"]
        self.assertEqual(codes(asked), ["must_open"] * 6 + ["must_waived"])
        self.assertIn("Exclusivity conditional on targets.", asked[0]["text"])
        self.assertEqual(asked[6]["text"], "A must clause was marked as not relevant in the agreement with Nordic: IP and brand. "
                                           "Why is it not needed here?")
        self.assertEqual((payload["tiers"][0]["agreed"], payload["tiers"][0]["clauses"][1]["status"]), (1, "discussed"))
        self.cover(partner, *["%s=agreed" % clause for clause in MUST])
        code, payload = self.view("agreement", partner)
        self.assertEqual((code, codes(payload["findings"]), payload["tiers"][0]["agreed"]), (0, ["wanted_open"], 8))
        self.cover(partner, "ip=open")
        self.assertTrue(self.view("agreement", partner, "he")[1]["findings"][0]["text"].startswith(
            "סעיף חובה שעוד לא סוכם עם Nordic: IP ומותג. הכול נשאר שלכם."))

    def test_wanted_is_summed_and_a_secured_jackpot_is_noted(self):
        partner = self.partner()
        self.cover(partner, *["%s=agreed" % clause for clause in MUST])
        self.cover(partner, "upside=agreed", "registration=discussed", "support_split=not_relevant", "purchase=agreed",
                   "plan=discussed", "advance=agreed")
        payload = self.view("agreement", partner)[1]
        self.assertEqual(codes(payload["findings"]), ["wanted_open", "jackpot_won"])
        self.assertEqual(payload["findings"][0]["text"],
                         "Wanted clauses not agreed yet with Nordic: Deal Registration, Training and certification, Non-compete, "
                         "A right to join meetings, A limited tail.")
        self.assertEqual((payload["findings"][1]["severity"], payload["findings"][1]["text"]),
                         ("note", "Jackpot clauses secured with Nordic: A minimum purchase commitment or a purchase of demo units, "
                                  "An advance or upfront payment."))
        self.assertEqual([(tier["agreed"], tier["of"]) for tier in payload["tiers"]], [(8, 8), (1, 7), (2, 5)])
        self.cover(partner, "registration=agreed", "training=agreed", "noncompete=agreed", "meetings=agreed", "tail=agreed")
        self.assertEqual(self.found("agreement", partner), ["jackpot_won"])

    def test_marks_are_checked(self):
        partner = self.partner()
        for pair in ("territory=signed", "margin=agreed"):
            self.refused("cover", "--partner", partner, pair)
        self.refused("cover", "--partner", "P9", "territory=agreed")
        self.assertEqual(self.ok("cover", "--partner", partner)["record"], {})
        self.cover(partner, "territory=agreed")
        self.assertEqual(self.ok("cover", "--partner", partner)["record"], {"territory": "agreed"})
        other = self.partner(name="Baltic")
        self.assertEqual(self.ok("cover", "--partner", other)["record"], {})

    def test_exclusivity_has_a_territory_and_named_accounts(self):
        partner = self.partner("exclusivity=earned")
        payload = self.view("agreement", partner)[1]
        self.assertEqual(payload["exclusivity"]["text"], "Earned exclusivity")
        self.assertTrue(payload["exclusivity"]["how"].startswith("The first year is non-exclusive."))
        asked = {entry["code"]: entry["text"] for entry in payload["findings"]}
        self.assertTrue(asked["exclusive_no_territory"].startswith("An exclusivity model was chosen with Nordic, and no territory is recorded."))
        self.assertTrue(asked["exclusive_no_accounts"].startswith("An exclusivity model was chosen with Nordic, and there is no list of Named Accounts"))
        self.change(partner, "territory=Sweden")
        self.case("named_accounts=Acme")
        self.assertEqual(set(self.found("agreement", partner)) & {"exclusive_no_territory", "exclusive_no_accounts"}, set())
        self.case("defense=yes")
        self.assertTrue(self.text("agreement", "defense_note", partner).startswith("Defense: Define in the agreement who holds the export license"))
        self.refused("partner", "--id", partner, "exclusivity=total")


class BriefTest(IndirectCase):
    def brief(self, partner, lang="en"):
        return self.run_text("brief", "--partner", partner, "--lang", lang)

    def test_an_empty_brief_says_what_is_not_set_and_asks(self):
        partner = self.partner()
        code, out, _ = self.brief(partner)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith(
            "# A brief for the venture's lawyer: the agreement with Nordic\n\nThis is a business brief prepared by the venture. It is "
            "not legal advice, and it holds no contract wording. The authority on contracts and law is the venture's lawyer.\n\n"
            "## The deal\n\n- Kind of partner: Not set\n- Territory: Not set\n- Exclusivity: Non-exclusive\n"
            "- Customers that stay direct (Named Accounts): Not set\n\n## What the agreement must hold, from the business side\n\n"
            "| Clause | Why it matters to the business | Status with the partner |\n| --- | --- | --- |\n"
            "| A defined territory and segment | Prevents locking markets the distributor does not really cover | Not raised yet |\n"))
        self.assertEqual(out.count("| Not raised yet |"), 20)
        self.assertIn("\n## Wanted and jackpot\n\n| Clause | Tier | Why it matters to the business | Status with the partner |\n"
                      "| --- | --- | --- | --- |\n| A tiered margin (upside) | Wanted | Above the target the margin rises.", out)
        self.assertIn("\n## Limits on exclusivity, in every model\n\n- A narrowly defined territory (a country, not a continent)\n"
                      "- A fixed term\n- A list of Named Accounts that stays with you\n\n## Flexibility\n\n"
                      "- The venture is willing to give up: Not set\n- The venture does not give up: Not set\n\n"
                      "## Open questions for the lawyer\n\nNothing recorded yet.\n", out)
        self.assertNotIn("Compliance", out)
        self.assertNotIn("## Defense", out)

    def test_a_full_brief(self):
        partner = self.partner("type=distributor", "territory=Sweden", "exclusivity=carved", "aims=upside,purchase",
                               "flex_yes=The margin above the target", "flex_no=The Named Accounts", "lawyer_questions=Which law governs?")
        self.case("named_accounts=Acme, Bolt")
        self.ok("cover", "--partner", partner, "--write", *["%s=agreed" % clause for clause in MUST], "purchase=discussed")
        code, out, _ = self.brief(partner)
        self.assertEqual(code, 0)
        self.assertIn("- Kind of partner: Distributor\n- Territory: Sweden\n- Exclusivity: Carved exclusivity\n"
                      "- Customers that stay direct (Named Accounts): Acme, Bolt\n", out)
        self.assertIn("| IP and brand | Everything stays yours. The distributor gets a limited license to use the brand | Agreed |\n", out)
        self.assertIn("| A tiered margin (upside) | Wanted | Above the target the margin rises. The distributor earns more by selling "
                      "more | Not raised yet. The venture aims for this |\n", out)
        self.assertIn("| A minimum purchase commitment or a purchase of demo units | Jackpot | The distributor puts money in. It is the "
                      "strongest currency of commitment | Raised, not yet agreed. The venture aims for this |\n", out)
        self.assertIn("| Deal Registration | Wanted | Whoever registered a deal first is protected. Prevents conflict among partners and "
                      "between them and you | Not raised yet |\n", out)
        self.assertIn("- The venture is willing to give up: The margin above the target\n- The venture does not give up: The Named Accounts\n", out)
        self.assertTrue(out.endswith("## Open questions for the lawyer\n\nWhich law governs?\n"))

    def test_the_brief_asks_for_the_business_line_and_is_written_in_hebrew(self):
        partner = self.partner("type=distributor")
        self.ok("cover", "--partner", partner, "--write", *["%s=agreed" % clause for clause in MUST])
        target = self.folder + "/brief.md"
        code, payload = self.run_json("brief", "--partner", partner, "--out", target, "--lang", "en")
        self.assertEqual((code, codes(payload["findings"], "ask")), (1, ["brief_no_limits"]))
        self.assertEqual(payload["findings"][-1]["text"],
                         "What are you not willing to give up in the agreement? The lawyer needs the business line before drafting.")
        self.change(partner, "flex_no=The Named Accounts", "exclusivity=earned")
        code, payload = self.run_json("brief", "--partner", partner, "--out", target)
        self.assertEqual(codes(payload["findings"], "ask"), ["exclusive_no_territory", "exclusive_no_accounts"])
        with open(target, encoding="utf-8") as handle:
            hebrew = handle.read()
        self.assertTrue(hebrew.startswith("# דף הנחיות לעורך הדין: ההסכם עם Nordic\n\nזה דף עסקי שהכין המיזם. הוא אינו ייעוץ משפטי, "
                                          "ואין בו ניסוח של סעיפים."))
        self.assertIn("- סוג השותף: מפיץ (Distributor)\n- טריטוריה: לא נקבע\n- בלעדיות: בלעדיות נרכשת (Earned)\n", hebrew)
        self.assertIn("| טריטוריה ומגזר מוגדרים | מונע נעילה של שווקים שהמפיץ לא באמת מכסה | סוכם |", hebrew)
        self.assertIn("| מרווח מדורג (Upside) | רצוי | ", hebrew)

    def test_an_agents_brief_holds_the_compliance_rules_and_a_defense_ventures_the_note(self):
        partner = self.partner("type=agent", "commission_proportional=yes", "anti_bribery=no")
        out = self.brief(partner)[1]
        self.assertIn("\n## Compliance: commissions on deals with public bodies\n\n- A commission proportional to the work: In place\n"
                      "- Payment only to the agent's business account in the country where they operate: Not yet\n"
                      "- A basic background check before signing: Not yet\n- An anti-bribery clause in the agreement: Not yet\n\n"
                      "## Flexibility\n", out)
        self.assertNotIn("## Defense", out)
        self.case("defense=yes")
        out = self.brief(partner)[1]
        self.assertIn("\n## Defense\n\nDefine in the agreement who holds the export license, who signs the end-user statement, and what "
                      "happens to the agreement if the license is not approved.", out)
        self.assertIn("\n## דיפנס\n\nהגדירו בהסכם מי מחזיק ברישיון היצוא", self.brief(partner, "he")[1])


class TrialTest(IndirectCase):
    def trial(self, partner, lang="en", today=None):
        return self.run_text("trial", "--partner", partner, "--lang", lang, *(["--today", today] if today else []))

    def test_a_trial_with_nothing_set_asks_for_its_three_parts(self):
        partner = self.partner()
        code, out, _ = self.trial(partner)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith(
            "# A trial period plan: Nordic\n\nBy the guide: 90 days, not exclusive, a defined list of customers, one activity goal.\n\n"
            "- Start: Not set\n- End: Not set\n- The customers in the trial: Not set\n- The activity goal: Not set\n\n"
            "## The rhythm\n\n| How often | What is done | Output |\n| --- | --- | --- |\n"
            "| Weekly, in the first 90 days | A 30-minute pipeline sync with the owner of the product line | A list of deals with a "
            "stage and a next step |\n"))
        self.assertIn("\n## What is measured\n\n- First meetings a month: The earliest activity measure. Zero meetings, zero deals in "
                      "half a year\n", out)
        self.assertTrue(out.endswith("\n## At the end of the period\n\nAt the end of the period one decision is made: go on to an "
                                     "agreement, correct or part ways.\n"))
        payload = self.run_json("trial", "--partner", partner, "--lang", "en", "--out", self.folder + "/trial.md")[1]
        self.assertEqual(codes(payload["findings"]), ["trial_no_start", "trial_no_accounts", "trial_no_goal"])
        self.assertEqual([entry["text"] for entry in payload["findings"]],
                         ["The trial with Nordic has no start date. When does it start?",
                          "The trial with Nordic has no defined list of customers. Which customers does it cover?",
                          "The trial with Nordic has no activity goal. What is the one goal that is measured?"])

    def test_a_trial_runs_ninety_days(self):
        partner = self.partner("trial_start=2026-12-01", "trial_accounts=Acme, Bolt", "trial_goal=Six first meetings")
        code, out, _ = self.trial(partner)
        self.assertEqual(code, 0)
        self.assertIn("- Start: 2026-12-01\n- End: 2027-03-01\n- The customers in the trial: Acme, Bolt\n"
                      "- The activity goal: Six first meetings\n", out)
        hebrew = self.trial(partner, "he")[1]
        self.assertTrue(hebrew.startswith("# תוכנית לתקופת ניסיון: Nordic\n\nלפי המדריך: 90 יום, לא בלעדי, רשימת לקוחות מוגדרת, "
                                          "יעד פעילות אחד.\n\n- התחלה: 2026-12-01\n- סיום: 2027-03-01\n"))

    def test_a_trial_is_not_exclusive(self):
        partner = self.partner("trial_start=2026-12-01", "trial_accounts=Acme", "trial_goal=Six first meetings", "exclusivity=earned")
        payload = self.run_json("trial", "--partner", partner, "--lang", "en", "--out", self.folder + "/trial.md")[1]
        self.assertEqual(codes(payload["findings"]), ["trial_exclusive"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "Exclusivity is recorded for Nordic before the trial was decided. By the guide the trial period is "
                                 "not exclusive. What was decided?"))
        self.change(partner, "decision=go")
        self.assertEqual(self.trial(partner)[0], 0)

    def test_a_trial_that_ended_waits_for_a_decision(self):
        partner = self.partner("trial_start=2026-09-02", "trial_accounts=Acme", "trial_goal=Six first meetings")
        self.assertEqual(self.trial(partner)[0], 0, "the last day is not after the end")
        payload = self.run_json("trial", "--partner", partner, "--lang", "en", "--today", "2026-12-02", "--out", self.folder + "/t.md")[1]
        self.assertEqual(codes(payload["findings"]), ["trial_ended"])
        self.assertEqual(payload["findings"][0]["text"],
                         "The trial with Nordic ended on 2026-12-01, and there is no decision. Continue, correct or part ways?")
        self.change(partner, "decision=no")
        self.assertEqual(self.trial(partner, today="2026-12-02")[0], 0)


class ChannelTest(IndirectCase):
    def report(self, partner, *pairs):
        return self.ok("report", "--partner", partner, "--write", *pairs)["added"]

    def test_the_numbers_of_a_month_are_filed(self):
        partner = self.partner()
        filed = self.report(partner, "date=2026-11-30", "meetings=4", "registered=2", "certified=3", "won=1", "lost=2", "user_calls=5")
        self.assertEqual((filed["id"], filed["date"], filed["created"], filed["meetings"]), ("Q1", "2026-11-30", self.TODAY, 4))
        self.assertEqual(self.report(partner, "date=2026-12-31")["id"], "Q2")
        self.assertEqual([row["id"] for row in self.ok("report", "--partner", partner)["records"]], ["Q1", "Q2"])
        self.assertIn("date is required", self.refused("report", "--partner", partner, "meetings=4"))
        for pair in ("meetings=many", "visits=3", "date=soon"):
            self.refused("report", "--partner", partner, "date=2026-11-30", pair)
        other = self.partner(name="Baltic")
        self.assertEqual(self.ok("report", "--partner", other)["records"], [])
        self.assertEqual(self.report(other, "date=2026-11-30")["id"], "Q1")

    def test_a_partner_that_has_not_signed_is_not_measured(self):
        partner = self.partner()
        code, payload = self.view("channel", partner)
        self.assertEqual((code, payload["findings"]), (0, []))
        self.assertEqual((payload["partner"], payload["name"], payload["days_active"], payload["reports"], payload["last"]),
                         (partner, "Nordic", None, 0, None))
        self.assertEqual(payload["totals"], {"meetings": 0, "registered": 0, "certified": 0, "won": 0, "lost": 0, "user_calls": 0})
        self.assertEqual((len(payload["cadence"]), len(payload["metrics"]), len(payload["rules"])), (3, 5, 3))
        self.assertEqual(payload["rules"][1]["text"], "One price to the customer. You never offer directly a lower price than the distributor's.")
        self.assertEqual([(row["id"], row["in_place"]) for row in payload["mechanisms"]][:2], [("registration", False), ("joint_meetings", False)])

    def test_a_new_channel_is_synced_weekly_and_reports_monthly(self):
        partner = self.partner("signed_on=2026-11-21")
        code, payload = self.view("channel", partner)
        self.assertEqual((code, payload["days_active"]), (1, 10))
        self.assertEqual(codes(payload["findings"]), ["weekly_sync", "no_reports", "no_cycle_days", "mechanisms_missing"])
        self.assertEqual([entry["severity"] for entry in payload["findings"]], ["note", "ask", "ask", "ask"])
        self.assertEqual(payload["findings"][0]["text"], "The channel with Nordic is in its first 90 days: a weekly 30-minute pipeline "
                                                         "sync with the owner of the product line.")
        self.assertTrue(payload["findings"][1]["text"].startswith("There is no monthly report from Nordic."))
        self.assertTrue(payload["findings"][2]["text"].startswith("The length of your sales cycle is not recorded"))
        self.assertEqual(payload["findings"][3]["text"],
                         "Mechanisms for keeping contact with the end customer that are not in place with Nordic: End-customer "
                         "registration, Joint meetings, A founder's onboarding call, Direct Tier 2 support, A win / loss report, "
                         "Product telemetry. Which of them go into the agreement?")
        self.assertIn("weekly_sync", self.found("channel", partner, today="2027-02-19"))
        self.assertNotIn("weekly_sync", self.found("channel", partner, today="2027-02-20"))

    def test_the_mechanisms_that_keep_the_end_customer_close(self):
        partner = self.partner("signed_on=2026-11-21", "mechanisms=registration,founder_call")
        payload = self.view("channel", partner)[1]
        self.assertEqual([row["id"] for row in payload["mechanisms"] if row["in_place"]], ["registration", "founder_call"])
        self.assertIn("not in place with Nordic: Joint meetings, Direct Tier 2 support, A win / loss report, Product telemetry.",
                      self.text("channel", "mechanisms_missing", partner))
        self.change(partner, "mechanisms=registration,joint_meetings,founder_call,tier2,win_loss,telemetry")
        self.assertNotIn("mechanisms_missing", self.found("channel", partner))
        self.refused("partner", "--id", partner, "mechanisms=coffee")

    def test_two_sales_cycles_with_no_first_deal(self):
        partner = self.partner("signed_on=2026-08-03")
        self.ready("cycle_days=60")
        self.assertEqual(self.view("channel", partner)[1]["days_active"], 120)
        self.assertEqual(set(self.found("channel", partner)) & {"no_first_deal", "no_cycle_days"}, set())
        self.assertEqual(self.text("channel", "no_first_deal", partner, today="2026-12-02"),
                         "121 days have passed since signing with Nordic with no first deal, more than two sales cycles (120 days). "
                         "By the guide something is broken. What?")
        self.change(partner, "first_deal_on=2026-11-30")
        self.assertNotIn("no_first_deal", self.found("channel", partner, today="2026-12-02"))
        other = self.partner("signed_on=2026-08-03", name="Baltic")
        self.report(other, "date=2026-10-31", "won=0")
        self.assertIn("no_first_deal", self.found("channel", other, today="2026-12-02"))
        self.report(other, "date=2026-11-30", "won=1")
        self.assertNotIn("no_first_deal", self.found("channel", other, today="2026-12-02"))

    def test_the_last_report_is_the_latest_by_date(self):
        partner = self.partner("signed_on=2026-06-01")
        self.report(partner, "date=2026-11-30", "meetings=0", "registered=1")
        self.report(partner, "date=2026-10-31", "meetings=3", "won=1", "lost=2")
        payload = self.view("channel", partner)[1]
        self.assertEqual((payload["reports"], payload["last"]["id"], payload["last"]["date"]), (2, "Q1", "2026-11-30"))
        self.assertEqual(payload["totals"], {"meetings": 3, "registered": 1, "certified": 0, "won": 1, "lost": 2, "user_calls": 0})
        entry = [row for row in payload["findings"] if row["code"] == "no_first_meetings"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("ask", "The last report of Nordic, of 2026-11-30, shows no first meeting. Zero meetings, zero deals in half "
                                 "a year. What is holding them back?"))
        self.assertNotIn("no_reports", codes(payload["findings"]))
        self.report(partner, "date=2026-12-01", "meetings=2")
        self.assertNotIn("no_first_meetings", self.found("channel", partner))
        self.report(partner, "date=2026-12-02", "registered=1")
        self.assertNotIn("no_first_meetings", self.found("channel", partner))

    def test_a_quarter_with_no_direct_conversation_with_end_users(self):
        partner = self.partner()
        self.report(partner, "date=2026-08-31", "user_calls=4", "meetings=1")
        self.report(partner, "date=2026-09-30", "meetings=1")
        self.report(partner, "date=2026-10-31", "user_calls=0", "meetings=1")
        self.assertNotIn("quarter_without_users", self.found("channel", partner))
        self.report(partner, "date=2026-11-30", "meetings=1")
        self.assertTrue(self.text("channel", "quarter_without_users", partner).startswith(
            "The last three reports of Nordic record no direct conversation with end users."))
        self.report(partner, "date=2026-12-01", "user_calls=1", "meetings=1")
        self.assertNotIn("quarter_without_users", self.found("channel", partner))
        other = self.partner(name="Baltic")
        for day in ("2026-10-31", "2026-11-30"):
            self.report(other, "date=" + day, "meetings=1")
        self.assertNotIn("quarter_without_users", self.found("channel", other))

    def test_the_defense_notes_on_the_channel(self):
        partner = self.partner()
        self.case("defense=yes")
        notes = [entry["text"] for entry in self.view("channel", partner)[1]["findings"]]
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[0].startswith("Defense: Access to the end user is usually limited for security reasons."))
        self.assertTrue(notes[1].startswith("Defense: With classified customers there are no recordings."))


class ReferTest(IndirectCase):
    def items(self):
        return self.saved().get("referrals", {}).get("indirect-gtm", {}).get("items")

    def test_nothing_is_referred_before_the_founder_starts_on_the_gate(self):
        self.case("defense=no")
        self.kit("playbook=ready")
        self.assertNotIn("referrals", self.saved())

    def test_every_gate_item_that_does_not_hold_is_referred_by_its_id(self):
        self.ready("own_deals=1")
        self.assertEqual(self.saved()["referrals"], {"indirect-gtm": {"at": self.TODAY, "items": [
            {"code": "gate_closed", "detail": item} for item in ("sold", "case_study", "cycle", "price_list", "installs", "kit")],
            "since": []}})
        self.ready(*READY)
        self.assertEqual(self.items(), [{"code": "gate_closed", "detail": "kit"}])
        self.kit(*["%s=ready" % asset for asset in ASSETS])
        self.assertIsNone(self.items())
        self.ready("price_list=no", "own_deals=1")
        self.assertEqual(self.items(), [{"code": "gate_closed", "detail": "sold"}, {"code": "gate_closed", "detail": "price_list"}])


if __name__ == "__main__":
    unittest.main()
