import unittest
from decimal import Decimal

from helpers import TABLES, calc, clone, codes, fixture, state

D = Decimal


def basis(unit="customer", period="month", **extra):
    result = {"unit": unit, "period": period}
    result.update(extra)
    return result


def component(**fields):
    base = {"id": "x", "group": "usage", "label": "x", "amount": 100, "per": "customer",
            "timing": "monthly", "source": "s", "as_of": "2026-11-01"}
    base.update(fields)
    return base


class NormalizeTest(unittest.TestCase):
    def amount(self, comp, base):
        return calc.normalize_cost(comp, base)[0]

    def test_monthly_per_customer_is_unchanged(self):
        self.assertEqual(self.amount(component(), basis()), D(100))

    def test_once_is_spread_over_the_engagement(self):
        self.assertEqual(self.amount(component(timing="once", amount=2400), basis(engagement_months=24)), D(100))

    def test_own_spread_months_wins(self):
        comp = component(timing="once", amount=2400, spread_months=12)
        self.assertEqual(self.amount(comp, basis(engagement_months=24)), D(200))

    def test_per_unit_cost_in_a_customer_basis(self):
        self.assertEqual(self.amount(component(per="unit", amount=10), basis(units_per_customer=4)), D(40))

    def test_per_customer_cost_in_a_unit_basis(self):
        self.assertEqual(self.amount(component(amount=40), basis(unit="unit", units_per_customer=4)), D(10))

    def test_per_unit_once_is_spread_over_the_lifetime(self):
        comp = component(per="unit", timing="once", amount=1200)
        self.assertEqual(self.amount(comp, basis(unit="unit", lifetime_months=48, engagement_months=24)), D(25))

    def test_program_cost_is_spread_over_the_count(self):
        comp = component(per="program", timing="once", amount=96000, spread_count=500, spread_per="unit")
        self.assertEqual(self.amount(comp, basis(unit="unit", lifetime_months=48)), D(4))

    def test_monthly_cost_in_a_one_time_price(self):
        comp = component(per="unit", amount=6, months_included=36)
        self.assertEqual(self.amount(comp, basis(unit="unit", period="once")), D(216))

    def test_once_in_a_one_time_price_is_unchanged(self):
        comp = component(per="unit", timing="once", amount=1200)
        self.assertEqual(self.amount(comp, basis(unit="unit", period="once")), D(1200))

    def test_formula_shows_the_arithmetic(self):
        comp = component(amount=800, timing="once")
        self.assertEqual(calc.normalize_cost(comp, basis(unit="unit", units_per_customer=4, engagement_months=24))[1],
                         "800 / 4 / 24")

    def test_zero_and_small_amounts_are_amounts(self):
        self.assertEqual(calc.normalize_cost(component(amount=0), basis()), (D(0), "0", []))
        self.assertEqual(self.amount(component(amount="0.5"), basis()), D("0.5"))

    def test_whole_numbers_stay_whole(self):
        comp = component(per="program", amount=100, spread_count=3, spread_per="unit")
        self.assertEqual(self.amount(comp, basis(units_per_customer=3)), D(100))
        comp = component(per="unit", timing="once", amount=7)
        self.assertEqual(self.amount(comp, basis(units_per_customer=3, lifetime_months=7)), D(3))

    def test_missing_facts_become_questions(self):
        cases = [
            (component(per="unit"), basis(), "need_units_per_customer"),
            (component(), basis(unit="unit"), "need_units_per_customer"),
            (component(timing="once"), basis(), "need_engagement_months"),
            (component(per="unit", timing="once"), basis(unit="unit"), "need_lifetime_months"),
            (component(per="program", timing="once"), basis(), "need_spread_count"),
            (component(per="program", spread_count=10), basis(), "need_spread_count"),
            (component(), basis(period="once"), "need_months_included"),
        ]
        for comp, base, code in cases:
            amount, _, found = calc.normalize_cost(comp, base)
            self.assertIsNone(amount, code)
            self.assertEqual(codes(found, "ask"), [code])

    def test_bad_numbers_stop(self):
        for comp, code in ((component(amount="abc"), "cost_amount_invalid"),
                           (component(amount=-1), "cost_amount_negative"),
                           (component(per="team"), "cost_shape_invalid"),
                           (component(timing="yearly"), "cost_shape_invalid")):
            amount, _, found = calc.normalize_cost(comp, basis())
            self.assertIsNone(amount)
            self.assertEqual(codes(found, "stop"), [code])


class CostPictureTest(unittest.TestCase):
    def test_software_example(self):
        picture = calc.cost_picture(fixture("saas"), TABLES)
        self.assertEqual(picture["full_cost"], D(800))
        self.assertEqual(picture["delivery_cost"], D(400))
        self.assertEqual(picture["floor"], D(2000))
        self.assertEqual(picture["findings"], [])
        self.assertEqual(sum(picture["by_group"].values()), picture["full_cost"])

    def test_hardware_lease_example(self):
        picture = calc.cost_picture(fixture("hardware_lease"), TABLES)
        self.assertEqual(picture["track"], "hardware")
        self.assertEqual(picture["basis"]["unit"], "unit")
        self.assertEqual(picture["full_cost"].quantize(D("0.0001")), D("157.3333"))
        self.assertEqual(picture["floor"], picture["full_cost"] * 2)
        self.assertEqual(picture["findings"], [])

    def test_floor_is_cost_over_one_minus_margin(self):
        data = fixture("saas")
        for margin, floor in (("0", "800"), ("0.5", "1600"), ("0.75", "3200")):
            state.put(data, "pricing.cost.target_margin.value", D(margin))
            self.assertEqual(calc.cost_picture(data, TABLES)["floor"], D(floor))

    def test_margin_must_be_below_one_and_sourced(self):
        data = fixture("saas")
        for bad in (1, 1.2, -0.1, "x"):
            state.put(data, "pricing.cost.target_margin.value", bad)
            picture = calc.cost_picture(data, TABLES)
            self.assertIn("target_margin_invalid", codes(picture["findings"], "stop"))
            self.assertIsNone(picture["floor"])
        state.put(data, "pricing.cost.target_margin", {"value": 0.5, "source": " "})
        self.assertIn("target_margin_no_source", codes(calc.cost_picture(data, TABLES)["findings"], "ask"))
        state.put(data, "pricing.cost.target_margin", {})
        picture = calc.cost_picture(data, TABLES)
        self.assertIn("need_target_margin", codes(picture["findings"], "ask"))
        self.assertIsNone(picture["floor"])
        self.assertEqual(picture["full_cost"], D(800))

    def test_every_component_is_counted_once(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"].append(
            component(id="dup", group="acquisition", label="  founder SELLING hours "))
        found = calc.cost_picture(data, TABLES)["findings"]
        self.assertEqual(codes(found, "ask"), ["cost_duplicate"])
        twice = [item["params"] for item in found if item["code"] == "cost_duplicate"]
        self.assertEqual([(item["id"], item["other"], item["other_name"]) for item in twice],
                         [("dup", "c4", "Founder selling hours")])

    def test_every_number_needs_a_source_and_a_date(self):
        data = fixture("saas")
        first = data["pricing"]["cost"]["components"][0]
        first["source"], first["as_of"] = "", "yesterday"
        found = codes(calc.cost_picture(data, TABLES)["findings"], "ask")
        self.assertEqual(found, ["cost_no_source", "cost_no_date"])

    def test_a_group_is_counted_or_consciously_skipped(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"] = [c for c in data["pricing"]["cost"]["components"]
                                                 if c["group"] != "maintenance"]
        found = calc.cost_picture(data, TABLES)["findings"]
        self.assertEqual([item["params"]["group"] for item in found if item["code"] == "cost_group_not_counted"],
                         ["maintenance"])
        self.assertEqual(codes(found, "ask"), ["cost_group_not_counted"])
        state.put(data, "pricing.cost.not_applicable", {"maintenance": "part of support"})
        self.assertEqual(calc.cost_picture(data, TABLES)["findings"], [])

    def test_hardware_groups_are_asked_only_for_hardware(self):
        data = fixture("hardware_lease")
        state.put(data, "pricing.cost.not_applicable", {})
        asked = {item["params"]["group"] for item in calc.cost_picture(data, TABLES)["findings"]
                 if item["code"] == "cost_group_not_counted"}
        self.assertEqual(asked, {"inventory", "demo_units"})
        software = {item["params"].get("group") for item in calc.cost_picture(fixture("saas"), TABLES)["findings"]}
        self.assertFalse(software & {"bom", "nre", "warranty"})

    def test_incomplete_picture_has_no_floor(self):
        data = fixture("saas")
        state.put(data, "pricing.basis", {})
        picture = calc.cost_picture(data, TABLES)
        self.assertFalse(picture["complete"])
        self.assertIsNone(picture["full_cost"])
        self.assertIsNone(picture["floor"])
        self.assertIn("need_engagement_months", codes(picture["findings"], "ask"))

    def test_empty_and_unknown(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"] = []
        self.assertIn("cost_empty", codes(calc.cost_picture(data, TABLES)["findings"], "ask"))
        data["pricing"]["cost"]["components"] = [component(group="magic")]
        picture = calc.cost_picture(data, TABLES)
        self.assertIn("cost_group_unknown", codes(picture["findings"], "stop"))
        self.assertFalse(picture["complete"])

    def test_hardware_needs_a_sourced_lifetime(self):
        data = fixture("hardware_lease")
        del data["pricing"]["basis"]["lifetime_source"]
        self.assertIn("lifetime_no_source", codes(calc.cost_picture(data, TABLES)["findings"], "ask"))
        del data["pricing"]["basis"]["lifetime_months"]
        self.assertIn("basis_need_lifetime", codes(calc.cost_picture(data, TABLES)["findings"], "ask"))

    def test_only_a_stop_in_the_basis_blocks_the_arithmetic(self):
        data = fixture("hardware_lease")
        del data["pricing"]["basis"]["lifetime_source"]
        picture = calc.cost_picture(data, TABLES)
        self.assertEqual(codes(picture["findings"]), ["lifetime_no_source"])
        self.assertTrue(picture["complete"])
        self.assertEqual(picture["floor"], picture["full_cost"] * 2)
        data = fixture("saas")
        state.put(data, "pricing.basis.period", "yearly")
        picture = calc.cost_picture(data, TABLES)
        self.assertEqual((picture["complete"], picture["full_cost"], picture["floor"]), (False, None, None))
        self.assertEqual([row["amount"] for row in picture["components"]], [None] * 5)

    def test_challenges_travel_with_the_picture(self):
        data = fixture("saas")
        data["pricing"]["cost"]["challenges"] = ["Is founder time counted twice?"]
        data["pricing"]["value"]["challenges"] = ["Whose number is 90,000?"]
        self.assertEqual(calc.cost_picture(data, TABLES)["challenges"], ["Is founder time counted twice?"])
        self.assertEqual(calc.value_picture(data, TABLES)["challenges"], ["Whose number is 90,000?"])
        self.assertEqual(calc.value_picture(fixture("saas"), TABLES)["challenges"], [])

    def test_gross_margin_flag_can_be_overridden(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"][0]["gross_margin"] = False
        self.assertEqual(calc.cost_picture(data, TABLES)["delivery_cost"], D(220))


class ValuePictureTest(unittest.TestCase):
    def test_software_example(self):
        picture = calc.value_picture(fixture("saas"), TABLES)
        self.assertEqual(picture["annual_claimed"], D(144000))
        self.assertEqual(picture["annual_proven"], D(90000))
        self.assertEqual(picture["annual_supported"], D(24000))
        self.assertEqual(picture["ceiling_claimed"], D(12000))
        self.assertEqual(picture["ceiling_proven"], D(7500))
        self.assertEqual(picture["findings"], [])

    def test_rows_say_what_was_counted_and_what_is_proven(self):
        picture = calc.value_picture(fixture("saas"), TABLES)
        self.assertEqual([(row["id"], row["counted"], row["proven"]) for row in picture["components"]],
                         [("v1", True, True), ("v2", True, False), ("v3", True, False), ("v4", False, False)])

    def test_an_invalid_basis_stops_the_value_side_too(self):
        for path, bad in (("pricing.basis.period", "yearly"), ("pricing.basis.unit", "seat")):
            data = fixture("saas")
            state.put(data, path, bad)
            picture = calc.value_picture(data, TABLES)
            self.assertEqual(codes(picture["findings"], "stop"), ["basis_invalid"])
            self.assertEqual((picture["ceiling_claimed"], picture["ceiling_proven"], picture["complete"]),
                             (None, None, False))

    def test_zero_small_and_certain_are_all_valid(self):
        data = fixture("saas")
        components = data["pricing"]["value"]["components"]
        components[1]["amount_annual"] = 0
        components[2].update(probability=1, damage_annual=0)
        picture = calc.value_picture(data, TABLES)
        self.assertEqual((picture["findings"], picture["annual_claimed"]), ([], D(90000)))
        components[1]["amount_annual"] = "0.5"
        components[2].update(probability="0.5", damage_annual="0.5")
        picture = calc.value_picture(data, TABLES)
        self.assertEqual((picture["findings"], picture["annual_claimed"]), ([], D("90000.75")))

    def test_a_risk_given_as_one_number(self):
        data = fixture("saas")
        risk = data["pricing"]["value"]["components"][2]
        del risk["probability"], risk["damage_annual"]
        risk["amount_annual"] = 24000
        picture = calc.value_picture(data, TABLES)
        self.assertEqual((picture["findings"], picture["annual_supported"], picture["annual_claimed"]),
                         ([], D(24000), D(144000)))

    def test_a_bad_component_leaves_no_ceiling(self):
        for change in ({"amount_annual": "lots"}, {"kind": "magic"}):
            data = fixture("saas")
            data["pricing"]["value"]["components"][0].update(change)
            picture = calc.value_picture(data, TABLES)
            self.assertEqual((picture["ceiling_claimed"], picture["ceiling_proven"], picture["complete"]),
                             (None, None, False))

    def test_value_per_unit_per_month(self):
        data = fixture("hardware_lease")
        picture = calc.value_picture(data, TABLES)
        self.assertEqual(picture["ceiling_claimed"], D(875))
        self.assertEqual(picture["ceiling_proven"], D(750))
        del data["pricing"]["basis"]["units_per_customer"]
        picture = calc.value_picture(data, TABLES)
        self.assertIsNone(picture["ceiling_claimed"])
        self.assertEqual(codes(picture["findings"], "ask"), ["need_units_per_customer_value"])

    def test_strategic_value_never_enters_the_number(self):
        data = fixture("saas")
        data["pricing"]["value"]["components"][3]["amount_annual"] = 999999
        picture = calc.value_picture(data, TABLES)
        self.assertEqual(picture["annual_claimed"], D(144000))
        self.assertEqual(codes(picture["findings"], "note"), ["strategic_not_counted"])

    def test_risk_is_probability_times_damage(self):
        data = fixture("saas")
        risk = data["pricing"]["value"]["components"][2]
        risk["probability"], risk["damage_annual"] = D("0.25"), 100000
        self.assertEqual(calc.value_picture(data, TABLES)["annual_supported"], D(25000))
        for bad in (0, 1.5, -0.1, "x"):
            risk["probability"] = bad
            self.assertIn("value_amount_invalid", codes(calc.value_picture(data, TABLES)["findings"], "stop"))

    def test_only_customer_and_measured_numbers_are_proven(self):
        data = fixture("saas")
        components = data["pricing"]["value"]["components"]
        components[1]["source_type"] = "measured"
        self.assertEqual(calc.value_picture(data, TABLES)["annual_proven"], D(120000))
        components[0]["source_type"] = "guess"
        picture = calc.value_picture(data, TABLES)
        self.assertEqual(picture["annual_proven"], D(30000))
        self.assertIn("value_no_source_type", codes(picture["findings"], "ask"))

    def test_one_time_price_needs_a_horizon(self):
        data = fixture("hardware_lease")
        state.put(data, "venture.business_model", "hardware_sale")
        del data["pricing"]["basis"]["lifetime_months"]
        picture = calc.value_picture(data, TABLES)
        self.assertIsNone(picture["ceiling_claimed"])
        self.assertIn("need_value_horizon", codes(picture["findings"], "ask"))
        state.put(data, "pricing.basis.value_horizon_months", 24)
        picture = calc.value_picture(data, TABLES)
        self.assertEqual((picture["ceiling_claimed"], picture["ceiling_proven"]), (D(21000), D(18000)))

    def test_questions(self):
        data = fixture("saas")
        value = data["pricing"]["value"]
        value["alternative"] = ""
        value["components"][0].update(source="", as_of=None)
        found = codes(calc.value_picture(data, TABLES)["findings"], "ask")
        self.assertEqual(found, ["need_alternative", "value_no_source", "value_no_date"])
        value["components"] = [value["components"][3]]
        picture = calc.value_picture(data, TABLES)
        self.assertIn("value_empty", codes(picture["findings"], "ask"))
        self.assertIsNone(picture["ceiling_claimed"])
        value["components"] = [{"id": "z", "kind": "magic"}]
        self.assertIn("value_kind_unknown", codes(calc.value_picture(data, TABLES)["findings"], "stop"))
        value["components"] = [{"id": "z", "kind": "direct_saving", "amount_annual": -5}]
        self.assertIn("value_amount_invalid", codes(calc.value_picture(data, TABLES)["findings"], "stop"))


class CorridorTest(unittest.TestCase):
    def test_positive(self):
        span = calc.corridor(fixture("saas"), TABLES)
        self.assertEqual((span["status"], span["sign"], span["gap"]), ("ok", "positive", D(10000)))
        self.assertEqual((span["diagnosis"], span["below_cost"]), ([], False))

    def test_negative_stops_with_the_diagnosis(self):
        span = calc.corridor(fixture("negative"), TABLES)
        self.assertEqual((span["status"], span["sign"]), ("stop", "negative"))
        self.assertEqual(codes(span["findings"]), ["negative_corridor"])
        self.assertEqual([item["id"] for item in span["diagnosis"]], ["icp", "fit", "scope"])
        self.assertFalse(span["below_cost"])

    def test_negative_below_cost(self):
        data = fixture("negative")
        data["pricing"]["value"]["components"][0]["amount_annual"] = 6000
        span = calc.corridor(data, TABLES)
        self.assertEqual(codes(span["findings"]), ["negative_corridor_below_cost"])
        self.assertTrue(span["below_cost"])

    def test_ceiling_equal_to_full_cost_is_not_below_cost(self):
        data = fixture("negative")
        data["pricing"]["value"]["components"][0]["amount_annual"] = 9600
        span = calc.corridor(data, TABLES)
        self.assertEqual((span["ceiling_claimed"], span["full_cost"]), (D(800), D(800)))
        self.assertEqual((codes(span["findings"]), span["below_cost"]), (["negative_corridor"], False))

    def test_proven_value_equal_to_the_floor_is_enough(self):
        data = fixture("saas")
        data["pricing"]["value"]["components"][0]["amount_annual"] = 24000
        span = calc.corridor(data, TABLES)
        self.assertEqual((span["ceiling_proven"], span["floor"], span["status"]), (D(2000), D(2000), "ok"))
        data["pricing"]["value"]["components"][0]["amount_annual"] = 23999
        self.assertEqual(codes(calc.corridor(data, TABLES)["findings"], "ask"), ["corridor_unproven"])

    def test_ceiling_equal_to_floor_is_not_negative(self):
        data = fixture("negative")
        data["pricing"]["value"]["components"][0]["amount_annual"] = 24000
        self.assertEqual(calc.corridor(data, TABLES)["sign"], "positive")

    def test_corridor_on_unproven_value(self):
        data = fixture("saas")
        data["pricing"]["value"]["components"][0]["source_type"] = "founder_estimate"
        span = calc.corridor(data, TABLES)
        self.assertEqual((span["status"], span["sign"]), ("ask", "positive"))
        self.assertEqual(codes(span["findings"]), ["corridor_unproven"])

    def test_incomplete(self):
        data = fixture("saas")
        state.put(data, "pricing.cost.target_margin", {})
        span = calc.corridor(data, TABLES)
        self.assertEqual((span["status"], span["sign"]), ("ask", None))
        self.assertEqual(codes(span["findings"]), ["corridor_incomplete"])

    def test_a_stop_on_either_side_stops_the_corridor(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"][0]["amount"] = "many"
        span = calc.corridor(data, TABLES)
        self.assertEqual(span["status"], "stop")
        self.assertIsNone(span["sign"])


class RoiTest(unittest.TestCase):
    def test_rows(self):
        table = calc.roi_table(fixture("saas"), TABLES)
        low, high = table["rows"]
        self.assertEqual(low["position"], "below_floor")
        self.assertEqual(high["position"], "in_corridor")
        self.assertEqual(high["customer_keeps"], D(9000))
        self.assertEqual(high["customer_multiple"], D(4))
        self.assertEqual(high["share_captured"], D("0.25"))
        self.assertEqual(high["customer_keeps_proven"], D(4500))
        self.assertEqual(high["customer_multiple_proven"], D("2.5"))
        self.assertEqual(low["margin_on_full_cost"], D(700) / D(1500))
        self.assertEqual(low["gross_margin_delivery"], D(1100) / D(1500))
        self.assertTrue(low["agreed_in_writing"])
        self.assertFalse(high["agreed_in_writing"])
        self.assertEqual(high["gap_to_agreed"], D(1500))
        self.assertIsNone(low["gap_to_agreed"])

    def test_positions(self):
        table = calc.roi_table(fixture("saas"), TABLES, prices=[700, 800, 1999, 2000, 12000, 12001, 8000, 7500])
        self.assertEqual([row["position"] for row in table["rows"]],
                         ["below_cost", "below_floor", "below_floor", "in_corridor", "in_corridor",
                          "above_ceiling", "in_corridor", "in_corridor"])
        self.assertEqual([row["above_proven_value"] for row in table["rows"]],
                         [False, False, False, False, True, True, True, False])
        self.assertEqual([row["id"] for row in table["rows"]], ["p%d" % number for number in range(1, 9)])

    def test_price_against_what_customers_said(self):
        table = calc.roi_table(fixture("saas"), TABLES, prices=[800, 801, 4999, 5000])
        self.assertEqual([row["below_too_cheap"] for row in table["rows"]], [True, False, False, False])
        self.assertEqual([row["above_too_expensive"] for row in table["rows"]], [False, False, False, True])

    def test_no_table_in_a_negative_corridor(self):
        table = calc.roi_table(fixture("negative"), TABLES, prices=[1000])
        self.assertEqual((table["status"], table["rows"]), ("stop", []))

    def test_no_candidates_is_a_question_never_a_suggestion(self):
        data = fixture("saas")
        data["pricing"]["candidates"] = []
        table = calc.roi_table(data, TABLES)
        self.assertEqual(table["rows"], [])
        self.assertEqual(codes(table["findings"], "ask"), ["need_candidates"])

    def test_share_of_a_tiny_or_zero_value(self):
        data = state.new_state()
        data["pricing"]["cost"] = {
            "components": [component(amount=0)], "target_margin": {"value": 0, "source": "s"},
            "not_applicable": {group: "x" for group in ("onboarding", "acquisition", "founder_time", "maintenance")}}
        data["pricing"]["value"] = {"alternative": "nothing", "components": [
            {"id": "v", "kind": "direct_saving", "label": "v", "amount_annual": 12, "source_type": "customer_number",
             "source": "s", "as_of": "2026-11-01"}]}
        row = calc.roi_table(data, TABLES, prices=["0.5"])["rows"][0]
        self.assertEqual((row["position"], row["share_captured"], row["customer_multiple"]), ("in_corridor", D("0.5"), D(2)))
        data["pricing"]["value"]["components"][0]["amount_annual"] = 0
        row = calc.roi_table(data, TABLES, prices=["0.5"])["rows"][0]
        self.assertEqual((row["position"], row["share_captured"], row["customer_multiple"]), ("above_ceiling", None, D(0)))

    def test_bad_candidate(self):
        table = calc.roi_table(fixture("saas"), TABLES, prices=[0, "x", 2500])
        self.assertEqual(len(table["rows"]), 1)
        self.assertEqual(codes(table["findings"], "stop"), ["candidate_price_invalid"] * 2)


class WtpTest(unittest.TestCase):
    def test_band(self):
        band = calc.wtp_band(fixture("saas"))
        self.assertEqual(band["conversations"], 2)
        self.assertEqual((band["expected_low"], band["expected_high"], band["expected_median"]),
                         (D(2000), D(2500), D(2250)))
        self.assertEqual((band["too_cheap_max"], band["too_expensive_min"]), (D(800), D(5000)))
        self.assertFalse(band["inverted"])

    def test_odd_median_and_inverted_band(self):
        data = state.new_state()
        data["pricing"]["wtp"] = [{"who": "a", "expected": 3, "too_cheap": 900},
                                  {"who": "b", "expected": 1, "too_expensive": 700},
                                  {"who": "c", "expected": 2, "too_expensive": "lots"}]
        band = calc.wtp_band(data)
        self.assertEqual(band["expected_median"], D(2))
        self.assertTrue(band["inverted"])
        self.assertEqual(codes(band["findings"], "ask"), ["wtp_number_invalid", "wtp_band_inverted"])

    def test_median_of_four_and_a_band_that_only_touches(self):
        data = state.new_state()
        data["pricing"]["wtp"] = [{"who": name, "expected": number} for name, number in
                                  (("a", 10000), ("b", 1000), ("c", 3000), ("d", 2000))]
        self.assertEqual(calc.wtp_band(data)["expected_median"], D(2500))
        data["pricing"]["wtp"] = [{"who": "a", "too_cheap": 1000}, {"who": "b", "too_expensive": 1000}]
        band = calc.wtp_band(data)
        self.assertEqual((band["inverted"], codes(band["findings"], "ask")), (True, ["wtp_band_inverted"]))

    def test_empty(self):
        band = calc.wtp_band(state.new_state())
        self.assertEqual((band["conversations"], band["expected_median"], band["too_cheap_max"]), (0, None, None))


class EvidenceTest(unittest.TestCase):
    def test_view(self):
        view = calc.evidence_view(fixture("saas"), TABLES)
        self.assertEqual(view["highest_agreed_price"], D(1500))
        self.assertEqual(view["components_without_evidence"], ["v3"])
        self.assertEqual(view["by_component"], {"v1": ["e1"], "v2": ["e2"]})
        self.assertEqual(view["findings"], [])

    def test_only_binding_evidence_sets_the_agreed_price(self):
        data = fixture("saas")
        data["pricing"]["evidence"] += [
            {"id": "e3", "type": "loi", "price": 9000, "date": "2026-11-01"},
            {"id": "e4", "type": "signed_offer", "price": 2200, "date": "2026-11-02"},
            {"id": "e5", "type": "signed_offer", "date": "today"},
            {"id": "e6", "type": "rumour"}]
        view = calc.evidence_view(data, TABLES)
        self.assertEqual(view["highest_agreed_price"], D(2200))
        self.assertEqual(codes(view["findings"], "ask"), ["evidence_binding_no_price", "evidence_no_date"])
        self.assertEqual(codes(view["findings"], "stop"), ["evidence_type_unknown"])

    def test_a_price_that_is_not_a_number_is_asked_about(self):
        data = fixture("saas")
        data["pricing"]["evidence"][1]["price"] = "a lot"
        view = calc.evidence_view(data, TABLES)
        self.assertEqual((codes(view["findings"], "ask"), view["highest_agreed_price"]),
                         (["evidence_price_invalid"], D(1500)))

    def test_nothing_agreed(self):
        self.assertIsNone(calc.evidence_view(fixture("negative"), TABLES)["highest_agreed_price"])

    def test_evidence_must_point_at_a_real_component(self):
        data = fixture("saas")
        data["pricing"]["evidence"][1]["supports"] = ["v2", "v9"]
        view = calc.evidence_view(data, TABLES)
        self.assertEqual([item["params"]["target"] for item in view["findings"]], ["v9"])
        self.assertEqual(codes(view["findings"], "ask"), ["evidence_supports_unknown"])
        self.assertEqual(view["by_component"]["v2"], ["e2"])


class PilotTest(unittest.TestCase):
    """The software example: 1,200 a month of running cost for six months, 14,400 paid up front."""

    def data(self, name="saas", **pilot):
        data = fixture(name)
        base = {"list_price": 3000, "pilot_price": 0, "months": 6, "returns": ["logo", "data"],
                "discount_documented": True, "cash_on_hand": 240000, "monthly_burn": 20000,
                "transition": {"agreed": True}}
        base.update(pilot)
        data["pricing"]["pilot"] = {key: item for key, item in base.items() if item is not None}
        return data

    def test_free_pilot_that_meets_the_three_conditions(self):
        check = calc.pilot_check(self.data(), TABLES)
        self.assertEqual((check["kind"], check["status"], check["units"]), ("free", "ok", D(1)))
        self.assertEqual((check["cash_cost"], check["revenue"], check["net_cost"]), (D(15600), D(0), D(15600)))
        self.assertEqual(check["discount"], D(1))
        self.assertEqual(check["runway_before"], D(12))
        self.assertEqual(check["runway_after"], D("11.22"))
        self.assertEqual(check["months_consumed"], D("0.78"))
        self.assertEqual(check["conditions"], {"return_named": True, "recorded_against_list": True,
                                               "runway_carries_it": True})
        self.assertEqual(codes(check["findings"]), ["pilot_free", "pilot_cash_scope"])

    def test_cash_counts_one_time_costs_in_full(self):
        lines = {line["id"]: line["cash"] for line in calc.pilot_check(self.data(), TABLES)["cash_lines"]}
        self.assertEqual(lines, {"c1": D(1080), "c2": D(4800), "c3": D(3600), "c4": D(6000), "c5": D(120)})

    def test_costs_already_paid_or_inside_the_burn_are_left_out(self):
        check = calc.pilot_check(self.data(exclude=["c3", "c4"]), TABLES)
        self.assertEqual((check["cash_cost"], check["runway_after"]), (D(6000), D("11.7")))
        self.assertEqual([line["left_out"] for line in check["cash_lines"]],
                         [None, None, "excluded", "excluded", None])
        check = calc.pilot_check(self.data(exclude=["c3", "nope"]), TABLES)
        self.assertEqual([item["params"] for item in check["findings"] if item["code"] == "pilot_exclude_unknown"],
                         [{"ids": "nope"}])
        self.assertEqual(codes(check["findings"], "ask"), ["pilot_exclude_unknown"])

    def test_pilot_below_cost_nets_the_revenue(self):
        check = calc.pilot_check(self.data(pilot_price=300), TABLES)
        self.assertEqual((check["kind"], check["revenue"], check["net_cost"], check["discount"]),
                         ("below_cost", D(1800), D(13800), D("0.9")))
        self.assertEqual(calc.pilot_check(self.data(pilot_price=799), TABLES)["kind"], "below_cost")
        self.assertEqual(calc.pilot_check(self.data(pilot_price=800), TABLES)["kind"], "paid")

    def test_paid_pilot_still_shows_the_cash_it_ties_up(self):
        check = calc.pilot_check(self.data(pilot_price=1500), TABLES)
        self.assertEqual((check["kind"], check["revenue"], check["net_cost"]), ("paid", D(9000), D(6600)))
        self.assertEqual(check["conditions"], {"return_named": True, "recorded_against_list": True,
                                               "runway_carries_it": True})
        self.assertEqual(codes(check["findings"]), ["pilot_paid"])

    def test_paid_pilot_at_list_price_has_no_conditions(self):
        check = calc.pilot_check(self.data(pilot_price=3000, returns=None, discount_documented=None,
                                           cash_on_hand=None, monthly_burn=None), TABLES)
        self.assertEqual((check["kind"], check["net_cost"], check["conditions"], check["status"]),
                         ("paid", D(0), {}, "ok"))
        self.assertIsNone(check["runway_after"])

    def test_each_condition_is_reported(self):
        check = calc.pilot_check(self.data(returns=[" "]), TABLES)
        self.assertEqual(codes(check["findings"], "ask"), ["pilot_return_not_named"])
        self.assertFalse(check["conditions"]["return_named"])
        check = calc.pilot_check(self.data(discount_documented=False), TABLES)
        self.assertEqual(codes(check["findings"], "ask"), ["pilot_not_against_list"])
        self.assertFalse(check["conditions"]["recorded_against_list"])
        check = calc.pilot_check(self.data(list_price=None), TABLES)
        self.assertEqual(codes(check["findings"], "ask"), ["need_list_price"])
        self.assertFalse(check["conditions"]["recorded_against_list"])
        check = calc.pilot_check(self.data(cash_on_hand=None), TABLES)
        self.assertEqual(codes(check["findings"], "ask"), ["need_cash_and_burn"])
        self.assertIsNone(check["conditions"]["runway_carries_it"])
        check = calc.pilot_check(self.data(pilot_price=1500, returns=None, discount_documented=None), TABLES)
        self.assertEqual(codes(check["findings"], "ask"), ["pilot_return_not_named", "pilot_not_against_list"])

    def test_runway_that_ends_before_the_pilot(self):
        check = calc.pilot_check(self.data(cash_on_hand=100000), TABLES)
        self.assertEqual(check["runway_after"], D("4.22"))
        self.assertFalse(check["conditions"]["runway_carries_it"])
        self.assertEqual(codes(check["findings"], "ask"), ["pilot_runway_short"])
        edge = calc.pilot_check(self.data(cash_on_hand=135600), TABLES)
        self.assertEqual(edge["runway_after"], D(6))
        self.assertTrue(edge["conditions"]["runway_carries_it"])
        self.assertEqual(calc.pilot_check(self.data(cash_on_hand=135599), TABLES)["status"], "ask")

    def test_hardware_pilot_counts_units_and_leaves_out_program_and_end_of_life(self):
        check = calc.pilot_check(self.data("hardware_lease", list_price=600, pilot_price=100), TABLES)
        self.assertEqual((check["kind"], check["units"]), ("below_cost", D(4)))
        self.assertEqual((check["cash_cost"], check["revenue"], check["net_cost"]), (D(15752), D(2400), D(13352)))
        left_out = {line["id"]: line["left_out"] for line in check["cash_lines"] if line["left_out"]}
        self.assertEqual(left_out, {"h5": "program", "h13": "deferred"})
        fewer = calc.pilot_check(self.data("hardware_lease", list_price=600, pilot_price=100, units=2), TABLES)
        self.assertEqual((fewer["cash_cost"], fewer["revenue"]), (D(12476), D(1200)))

    def test_a_one_time_price_is_paid_once(self):
        data = state.new_state()
        state.put(data, "venture.business_model", "hardware_sale")
        state.put(data, "pricing.basis", {"units_per_customer": 4, "lifetime_months": 48, "lifetime_source": "lab"})
        data["pricing"]["cost"] = {"target_margin": {"value": "0.5", "source": "s"}, "components": [
            component(id="b", group="bom", label="Parts", amount=1200, per="unit", timing="once"),
            component(id="i", group="installation", label="Install", amount=800, per="customer", timing="once")]}
        data["pricing"]["pilot"] = {"list_price": 3000, "pilot_price": 1000, "months": 3}
        check = calc.pilot_check(data, TABLES)
        self.assertEqual(calc.cost_picture(data, TABLES)["full_cost"], D(1400))
        self.assertEqual((check["kind"], check["units"], check["cash_cost"], check["revenue"], check["net_cost"]),
                         ("below_cost", D(4), D(5600), D(4000), D(1600)))

    def test_missing_facts(self):
        self.assertEqual(codes(calc.pilot_check(fixture("saas"), TABLES)["findings"], "ask"), ["need_pilot"])
        self.assertIn("need_pilot_months", codes(calc.pilot_check(self.data(months=None), TABLES)["findings"], "ask"))
        self.assertIn("pilot_price_invalid", codes(calc.pilot_check(self.data(pilot_price=-1), TABLES)["findings"], "stop"))
        self.assertIn("pilot_units_invalid", codes(calc.pilot_check(self.data(units=0), TABLES)["findings"], "stop"))
        self.assertIn("pilot_no_transition", codes(calc.pilot_check(self.data(transition={}), TABLES)["findings"], "ask"))
        data = self.data()
        state.put(data, "pricing.cost.target_margin", {})
        state.put(data, "pricing.basis", {})
        check = calc.pilot_check(data, TABLES)
        self.assertIn("pilot_needs_cost", codes(check["findings"], "ask"))
        self.assertIsNone(check["net_cost"])


class DiscountsTest(unittest.TestCase):
    def test_gross_against_net(self):
        data = state.new_state()
        data["pricing"]["discounts"] = [
            {"customer": "A", "list_price": 3000, "actual_price": 1500, "reason": "design partner",
             "get": ["case_study"], "until": "2027-05-01"},
            {"customer": "B", "list_price": 3000, "actual_price": 3000},
            {"customer": "C", "list_price": 2000, "actual_price": 1000, "reason": "", "get": [], "until": "soon"},
            {"customer": "D", "list_price": 1000, "actual_price": 1200}]
        check = calc.discounts_check(data)
        self.assertEqual((check["gross"], check["net"], check["average_discount"]), (D(8000), D(5500), D("0.3125")))
        self.assertEqual([(item["code"], item["severity"], item["params"]["customer"]) for item in check["findings"]],
                         [("discount_no_reason", "ask", "C"), ("discount_no_return", "ask", "C"),
                          ("discount_no_end_date", "ask", "C"), ("discount_numbers_invalid", "stop", "D")])
        self.assertEqual([(deal["customer"], deal["discount"]) for deal in check["deals"]],
                         [("A", D("0.5")), ("B", D(0)), ("C", D("0.5"))])

    def test_a_free_deal_and_a_tiny_one_are_still_deals(self):
        data = state.new_state()
        data["pricing"]["discounts"] = [{"customer": "A", "list_price": "0.5", "actual_price": 0, "reason": "gift",
                                         "get": ["logo"], "until": "2027-01-01"}]
        check = calc.discounts_check(data)
        self.assertEqual((check["findings"], check["gross"], check["net"], check["average_discount"]),
                         ([], D("0.5"), D(0), D(1)))
        data["pricing"]["discounts"][0]["actual_price"] = "0.25"
        self.assertEqual(calc.discounts_check(data)["average_discount"], D("0.5"))

    def test_empty(self):
        check = calc.discounts_check(state.new_state())
        self.assertEqual((check["status"], check["average_discount"], codes(check["findings"], "note")),
                         ("ok", None, ["discounts_empty"]))


class BasisTest(unittest.TestCase):
    def test_defaults_follow_the_business_model(self):
        data = state.new_state()
        self.assertEqual(calc.basis_of(data, TABLES), {"unit": "customer", "period": "month"})
        for model, expected in (("hardware_sale", ("unit", "once")), ("hardware_service", ("unit", "month")),
                                ("service", ("customer", "month"))):
            state.put(data, "venture.business_model", model)
            base = calc.basis_of(data, TABLES)
            self.assertEqual((base["unit"], base["period"]), expected)
        state.put(data, "pricing.basis.unit", "customer")
        self.assertEqual(calc.basis_of(data, TABLES)["unit"], "customer")

    def test_invalid_basis_stops(self):
        data = clone(fixture("saas"))
        state.put(data, "pricing.basis.period", "yearly")
        self.assertIn("basis_invalid", codes(calc.cost_picture(data, TABLES)["findings"], "stop"))
        data = clone(fixture("hardware_lease"))
        state.put(data, "pricing.basis.units_per_customer", 0)
        self.assertIn("units_per_customer_invalid", codes(calc.cost_picture(data, TABLES)["findings"], "stop"))


if __name__ == "__main__":
    unittest.main()
