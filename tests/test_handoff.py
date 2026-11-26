import json
import unittest
from decimal import Decimal

from helpers import BANK, TABLES, clone, codes, fixture, handoff, state
from pincer_engine._core import provenance

D = Decimal
COST_SAID = "Cloud is 180 a month. Onboarding 4,800 once, travel 3,600, founder time 6,000. Upkeep 20. Margin 60%."
VALUE_SAID = "Analysts cost 90,000 a year. Faster cycle is worth 30,000. A fine of 240,000 at 10% a year."
PROOF_SAID = "Paid pilot at 1,500. They expected 2,500 or 2,000, said 6,000 or 5,000 is too much and 800 too cheap."


def said(data, **answers):
    for question, text in answers.items():
        state.put(data, "pricing.answers." + question, {"text": text, "at": "2026-11-26"})
    return data


def cost_handoff(data, **changes):
    cost = data["pricing"]["cost"]
    body = {"schema": handoff.HANDOFF, "role": "cost", "components": clone(cost["components"]),
            "target_margin": clone(cost["target_margin"]), "challenges": ["Is founder time counted twice?"]}
    body.update(changes)
    return body


def value_handoff(data, **changes):
    value = data["pricing"]["value"]
    body = {"schema": handoff.HANDOFF, "role": "value", "alternative": value["alternative"],
            "components": clone(value["components"]), "challenges": []}
    body.update(changes)
    return body


def evidence_handoff(data, **changes):
    pricing = data["pricing"]
    body = {"schema": handoff.HANDOFF, "role": "evidence", "evidence": clone(pricing["evidence"]),
            "wtp": clone(pricing["wtp"]), "discounts": [],
            "review": [{"id": "p1", "holds": "yes", "because": "signed", "missing": ""},
                       {"id": "p2", "holds": "partly", "because": "proven value is higher", "missing": "a signed offer"}],
            "challenges": ["What happens to the price after the pilot?"]}
    body.update(changes)
    return body


def gate(data, role, body):
    before = clone(data)
    found, changed = handoff.intake(data, TABLES, BANK, role, body)
    return found, changed, before


class PacketTest(unittest.TestCase):
    def setUp(self):
        self.data = said(fixture("saas"), P01="A claims triage product", C01=COST_SAID, V01=VALUE_SAID,
                         E01=PROOF_SAID, D01="1,500 or 3,000")

    def text(self, role):
        return json.dumps(handoff.packet(self.data, TABLES, BANK, role), default=str)

    def test_the_cost_role_sees_no_value(self):
        text = self.text("cost")
        for secret in ("Analyst hours saved", "90000", "90,000", "Manual triage", "customer_number",
                       "VP Operations", "paid_pilot", "too_expensive", "ceiling"):
            self.assertNotIn(secret, text)
        self.assertIn("Cloud and inference", text)

    def test_the_value_role_sees_no_cost(self):
        text = self.text("value")
        for secret in ("Cloud and inference", "4800", "4,800", "target_margin", "comparable AI ventures",
                       "floor", "full_cost", "engagement_months", "paid_pilot", "too_expensive"):
            self.assertNotIn(secret, text)
        self.assertIn("Analyst hours saved", text)

    def test_each_role_gets_its_own_answers(self):
        asked = {role: [item["id"] for item in handoff.packet(self.data, TABLES, BANK, role)["answers"]]
                 for role in handoff.ROLES}
        self.assertEqual(asked, {"cost": ["P01", "C01"], "value": ["P01", "V01"],
                                 "evidence": ["P01", "E01", "D01"]})

    def test_only_the_evidence_role_sees_both_arms(self):
        packet = handoff.packet(self.data, TABLES, BANK, "evidence")
        self.assertEqual(packet["corridor"], {"full_cost": 800, "floor": 2000, "ceiling_claimed": 12000,
                                              "ceiling_proven": 7500, "gap": 10000, "sign": "positive"})
        self.assertEqual([item["id"] for item in packet["candidates"]], ["p1", "p2"])
        self.assertEqual([item["id"] for item in packet["value_components"]], ["v1", "v2", "v3", "v4"])

    def test_cost_groups_follow_the_business_model(self):
        software = {group["id"] for group in handoff.packet(self.data, TABLES, BANK, "cost")["groups"]}
        hardware = {group["id"] for group in handoff.packet(fixture("hardware_lease"), TABLES, BANK, "cost")["groups"]}
        self.assertNotIn("bom", software)
        self.assertTrue({"bom", "nre", "warranty", "end_of_life"} <= hardware)
        self.assertTrue(software < hardware)

    def test_every_role_gets_the_profile_and_what_is_already_recorded(self):
        for role in handoff.ROLES:
            packet = handoff.packet(self.data, TABLES, BANK, role)
            self.assertEqual(packet["venture"], {"business_model": "software", "currency": "USD",
                                                 "name": "Claimly", "stage": "pre-seed"})
        existing = handoff.packet(self.data, TABLES, BANK, "evidence")["existing"]
        self.assertEqual((len(existing["evidence"]), len(existing["wtp"]), existing["discounts"]), (2, 2, []))
        self.data["pricing"]["discounts"] = [{"customer": "A", "list_price": 3000, "actual_price": 1500}]
        self.assertEqual(len(handoff.packet(self.data, TABLES, BANK, "evidence")["existing"]["discounts"]), 1)

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            handoff.packet(self.data, TABLES, BANK, "sales")


class CostGateTest(unittest.TestCase):
    def setUp(self):
        self.data = said(fixture("saas"), C01=COST_SAID)

    def test_a_clean_handoff_is_merged(self):
        body = cost_handoff(self.data, not_applicable={"other": "nothing else"})
        body["components"][0]["amount"] = 180
        found, changed, _ = gate(self.data, "cost", body)
        self.assertEqual((found, changed), ([], True))
        cost = self.data["pricing"]["cost"]
        self.assertEqual(cost["challenges"], ["Is founder time counted twice?"])
        self.assertEqual(cost["not_applicable"], {"other": "nothing else"})
        self.assertEqual(len(cost["components"]), 5)

    def refused(self, body, code, role="cost"):
        found, changed, before = gate(self.data, role, body)
        self.assertFalse(changed)
        self.assertEqual(self.data, before, "a refused hand-off must change nothing")
        self.assertEqual(codes(found, "stop"), [code])
        return found

    def test_shape(self):
        self.refused(None, "handoff_schema")
        self.refused([], "handoff_schema")
        self.refused(cost_handoff(self.data, schema="bizdev-cbo/handoff@0"), "handoff_schema")
        self.refused(cost_handoff(self.data, role="value"), "handoff_wrong_role")
        self.refused(cost_handoff(self.data, notes="x"), "handoff_unknown_field")
        self.refused(cost_handoff(self.data, components="many"), "handoff_invalid")
        self.refused(cost_handoff(self.data, components=["c1"]), "handoff_invalid")
        self.refused(cost_handoff(self.data, not_applicable=["usage"]), "handoff_invalid")
        self.refused(cost_handoff(self.data, target_margin={"value": "high"}), "handoff_invalid")
        self.refused(cost_handoff(self.data, target_margin=0.6), "handoff_invalid")

    def test_the_other_side_is_refused(self):
        for leak in ({"alternative": "manual work"}, {"ceiling": 12000}, {"wtp": []}, {"evidence": []}):
            found = self.refused(cost_handoff(self.data, **leak), "handoff_blindness")
            self.assertEqual(found[0]["params"]["fields"], list(leak)[0])
        body = cost_handoff(self.data)
        body["components"][0]["amount_annual"] = 90000
        self.refused(body, "handoff_blindness")
        body = cost_handoff(self.data)
        body["components"][0]["price"] = 3000
        self.refused(body, "handoff_blindness")

    def test_unknown_component_field(self):
        body = cost_handoff(self.data)
        body["components"][0]["confidence"] = "high"
        self.refused(body, "handoff_invalid")

    def test_arithmetic_stops_refuse_the_handoff(self):
        body = cost_handoff(self.data)
        body["components"][1]["amount"] = "about five thousand"
        self.refused(body, "cost_amount_invalid")
        body = cost_handoff(self.data)
        body["components"][1]["group"] = "magic"
        self.refused(body, "cost_group_unknown")
        self.refused(cost_handoff(self.data, target_margin={"value": 1.5, "source": "x"}), "target_margin_invalid")

    def test_dropped_components_are_flagged_and_merged(self):
        body = cost_handoff(self.data)
        del body["components"][2:4]
        found, changed, _ = gate(self.data, "cost", body)
        self.assertTrue(changed)
        self.assertEqual([(item["code"], item["severity"], item["params"]) for item in found
                          if item["code"] == "handoff_dropped"], [("handoff_dropped", "ask", {"ids": "c3, c4"})])
        self.assertEqual(len(self.data["pricing"]["cost"]["components"]), 3)

    def test_a_number_the_founder_did_not_state_is_asked_about(self):
        body = cost_handoff(self.data)
        body["components"][3]["amount"] = 6500
        body["target_margin"] = {"value": 0.65, "source": "peers"}
        found, changed, _ = gate(self.data, "cost", body)
        self.assertTrue(changed)
        self.assertEqual([(item["params"]["name"], item["params"]["number"]) for item in found],
                         [("Founder selling hours", "6500"), ("target_margin", "0.65")])
        self.assertEqual(codes(found, "ask"), ["handoff_number_unquoted"] * 2)

    def test_without_recorded_answers_the_source_cannot_be_checked(self):
        data = fixture("saas")
        found, changed, _ = gate(data, "cost", cost_handoff(data))
        self.assertTrue(changed)
        self.assertEqual(codes(found, "ask"), ["handoff_no_answers"])
        data = said(fixture("saas"), P01="Margin 60%, cloud 180", C01="")
        self.assertEqual(codes(gate(data, "cost", cost_handoff(data))[0]), ["handoff_no_answers"])
        data = said(fixture("saas"), V01=COST_SAID)
        self.assertEqual(codes(gate(data, "cost", cost_handoff(data))[0]), ["handoff_no_answers"])

    def test_keeps_what_the_handoff_does_not_carry(self):
        body = cost_handoff(self.data)
        del body["target_margin"]
        gate(self.data, "cost", body)
        self.assertEqual(self.data["pricing"]["cost"]["target_margin"]["value"], D("0.6"))
        self.assertEqual(len(self.data["pricing"]["value"]["components"]), 4)


class ValueGateTest(unittest.TestCase):
    def setUp(self):
        self.data = said(fixture("saas"), V01=VALUE_SAID)

    def test_a_clean_handoff_is_merged(self):
        found, changed, _ = gate(self.data, "value", value_handoff(self.data, alternative="Two analysts"))
        self.assertEqual((found, changed), ([], True))
        self.assertEqual(self.data["pricing"]["value"]["alternative"], "Two analysts")

    def test_the_other_side_is_refused(self):
        for leak in ({"target_margin": {"value": 0.5}}, {"floor": 2000}, {"full_cost": 800}):
            found, changed, before = gate(self.data, "value", value_handoff(self.data, **leak))
            self.assertEqual((codes(found), changed), (["handoff_blindness"], False))
            self.assertEqual(self.data, before)
        body = value_handoff(self.data)
        body["components"][0].update(group="usage", timing="monthly")
        found, changed, _ = gate(self.data, "value", body)
        self.assertEqual((found[0]["params"]["fields"], changed), ("group, timing", False))

    def test_arithmetic_stops_refuse_the_handoff(self):
        body = value_handoff(self.data)
        body["components"][2]["probability"] = 2
        found, changed, before = gate(self.data, "value", body)
        self.assertEqual((codes(found, "stop"), changed), (["value_amount_invalid"], False))
        self.assertEqual(self.data, before)
        body = value_handoff(self.data)
        body["components"][0]["kind"] = "magic"
        self.assertEqual(codes(gate(self.data, "value", body)[0], "stop"), ["value_kind_unknown"])

    def test_numbers_are_checked_against_the_founders_words(self):
        body = value_handoff(self.data)
        body["components"][0]["amount_annual"] = 95000
        body["components"][2]["probability"] = D("0.2")
        found, _, _ = gate(self.data, "value", body)
        self.assertEqual([(item["params"]["name"], item["params"]["number"]) for item in found],
                         [("Analyst hours saved", "95000"), ("Regulatory fine avoided", "0.2")])


class EvidenceGateTest(unittest.TestCase):
    def setUp(self):
        self.data = said(fixture("saas"), E01=PROOF_SAID)

    def test_a_clean_handoff_is_merged(self):
        found, changed, _ = gate(self.data, "evidence", evidence_handoff(self.data))
        self.assertEqual((found, changed), ([], True))
        pricing = self.data["pricing"]
        self.assertEqual([item["holds"] for item in pricing["evidence_review"]], ["yes", "partly"])
        self.assertEqual(pricing["evidence_challenges"], ["What happens to the price after the pilot?"])
        self.assertEqual(len(pricing["cost"]["components"]), 5)

    def refused(self, body, code):
        found, changed, before = gate(self.data, "evidence", body)
        self.assertFalse(changed)
        self.assertEqual(self.data, before)
        self.assertEqual(codes(found, "stop"), [code])

    def test_review_must_be_about_prices_the_founder_weighs(self):
        self.refused(evidence_handoff(self.data, review=[{"id": "p9", "holds": "yes"}]), "handoff_invalid")
        self.refused(evidence_handoff(self.data, review=[{"id": "p1", "holds": "surely"}]), "handoff_invalid")
        self.refused(evidence_handoff(self.data, review=[{"id": "p1", "holds": "yes", "price": 9}]), "handoff_invalid")
        self.refused(evidence_handoff(self.data, review="fine"), "handoff_invalid")

    def test_lists_are_checked(self):
        self.refused(evidence_handoff(self.data, evidence=[{"id": "e9", "type": "rumour"}]), "evidence_type_unknown")
        self.refused(evidence_handoff(self.data, evidence={"id": "e1"}), "handoff_invalid")
        self.refused(evidence_handoff(self.data, wtp=[{"who": "x", "mood": "good"}]), "handoff_invalid")
        self.refused(evidence_handoff(self.data, discounts=[{"customer": "A", "list_price": 10, "actual_price": 20}]),
                     "discount_numbers_invalid")
        self.refused(evidence_handoff(self.data, recommendation=2500), "handoff_unknown_field")

    def test_dropped_evidence_and_unquoted_prices(self):
        body = evidence_handoff(self.data)
        body["evidence"] = [{"id": "e1", "type": "signed_offer", "price": 2200, "supports": ["v1"],
                             "detail": "Signed offer", "date": "2026-11-20"}]
        found, changed, _ = gate(self.data, "evidence", body)
        self.assertTrue(changed)
        self.assertEqual([(item["code"], item["params"]) for item in found],
                         [("handoff_dropped", {"ids": "e2"}),
                          ("handoff_number_unquoted", {"name": "Signed offer", "number": "2200"})])

    def test_a_price_conversation_may_carry_a_note_and_names_who_said_it(self):
        body = evidence_handoff(self.data)
        body["wtp"][0].update(note="said it twice", expected=2600)
        found, changed, _ = gate(self.data, "evidence", body)
        self.assertTrue(changed)
        self.assertEqual([(item["code"], item["params"]) for item in found],
                         [("handoff_number_unquoted", {"name": "VP Operations", "number": "2600"})])
        self.assertEqual(self.data["pricing"]["wtp"][0]["note"], "said it twice")

    def test_lists_the_handoff_leaves_out_are_kept(self):
        body = evidence_handoff(self.data)
        del body["wtp"], body["discounts"]
        gate(self.data, "evidence", body)
        self.assertEqual(len(self.data["pricing"]["wtp"]), 2)


class ProvenanceTest(unittest.TestCase):
    def test_numbers_as_people_write_them(self):
        cases = {
            "cloud is 180 and onboarding 4,800": {D(180), D(4800)},
            "margin of 60%": {D(60), D("0.6")},
            "about 3k, maybe 3 thousand, 2M": {D(3), D(3000), D(2), D(2000000)},
            "5K a month and 4 million a year": {D(5), D(5000), D(4), D(4000000)},
            "בערך 3 אלף בחודש ו-2 מיליון בשנה": {D(3), D(3000), D(2), D(2000000)},
            "probability 0.25, version v2, 12kg, 3 אלפים": {D("0.25"), D(12), D(3)},
            "1,5 is ambiguous": {D(1)},
            "": set(),
        }
        for text, expected in cases.items():
            self.assertEqual(provenance.numbers_in(text), expected, text)
        self.assertEqual(provenance.numbers_in(None), set())

    def test_quoted(self):
        self.assertTrue(provenance.quoted(D("0.6"), ["nothing here", "margin 60%"]))
        self.assertTrue(provenance.quoted(D("4800.00"), ["4,800 once"]))
        self.assertFalse(provenance.quoted(D(6000), ["60 hours at 100"]))
        self.assertFalse(provenance.quoted(D(1), []))


if __name__ == "__main__":
    unittest.main()
