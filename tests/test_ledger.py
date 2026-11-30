"""Leads, conversations, the effort log and records described by a table."""

import copy
import unittest
from decimal import Decimal

from helpers import SHARED, ledger, state

TODAY = "2026-12-01"
LEAD = SHARED["records"]["lead"]
TALK = SHARED["records"]["conversation"]
ACTION = SHARED["records"]["action"]
SPEC = {"shape": "list", "path": "demo.notes", "prefix": "N", "fields": {
    "text": {"required": True}, "color": {"choice": "sources"}, "kinds": {"choices": "currencies"},
    "on": {"date": True}, "size": {"number": True}, "weight": {"scale": [1, 5]}, "lead": {"ref": "leads"},
    "tags": {"list": True}, "done": {"flag": True}}}


def venture():
    data = state.new_state()
    for name, kind, channel, source in (("Acme", "enterprise", "event", "cold"), ("Bolt", "sme", "warm_contacts", "warm"),
                                        ("Core", "sme", "event", "cold")):
        ledger.new_lead(data, SHARED, {"name": name, "customer_type": kind, "channel": channel, "source": source},
                        "2026-11-01")
    return data


def clean(values, spec=SPEC, data=None, partial=False):
    return ledger.clean(spec, values, SHARED, data or venture(), partial=partial)


class TablesTest(unittest.TestCase):
    def test_ids_of_a_list_and_of_a_mapping(self):
        self.assertEqual(ledger.ids(SHARED["sources"]), ["warm", "cold"])
        self.assertEqual(ledger.ids({"b": 1, "a": 2}), ["b", "a"])

    def test_one_row_by_its_id(self):
        self.assertEqual(ledger.item(SHARED["sources"], "cold")["en"], "Cold approach")
        self.assertEqual(ledger.item({"a": {"x": 1}}, "a"), {"x": 1})
        for table in (SHARED["sources"], {"a": 1}):
            with self.assertRaises(state.StateError):
                ledger.item(table, "nobody")


class ParseTest(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(ledger.parse(["name=Acme", "note=a=b", "empty="]), {"name": "Acme", "note": "a=b", "empty": ""})
        self.assertEqual(ledger.parse([]), {})

    def test_what_is_not_a_pair_is_refused(self):
        for bad in ("name", "=value", ""):
            with self.assertRaises(state.StateError):
                ledger.parse([bad])


class CleanTest(unittest.TestCase):
    def test_every_kind_of_field(self):
        record = clean({"text": "  hello ", "color": "warm", "kinds": "time, money", "on": "2026-12-01", "size": "1,200.5",
                        "weight": "5", "lead": "L2", "tags": "a, ,b", "done": "Yes"})
        self.assertEqual(record, {"text": "hello", "color": "warm", "kinds": ["time", "money"], "on": "2026-12-01",
                                  "size": Decimal("1200.5"), "weight": 5, "lead": "L2", "tags": ["a", "b"], "done": True})

    def test_the_edges_of_each_kind(self):
        self.assertEqual(clean({"text": "x", "weight": "1"})["weight"], 1)
        self.assertEqual(clean({"text": "x", "size": "0"})["size"], Decimal("0"))
        self.assertEqual(clean({"text": "x", "done": "no"})["done"], False)
        self.assertEqual(clean({"text": "x", "done": "TRUE"})["done"], True)
        self.assertEqual(clean({"text": "x", "done": "false"})["done"], False)
        self.assertEqual(clean({"text": "x", "kinds": ""})["kinds"], [])

    def test_refusals_name_the_field(self):
        cases = {"color": "hot", "kinds": "time,gold", "on": "01/12/2026", "size": "-1", "weight": "6", "lead": "L9",
                 "done": "maybe"}
        for field, value in cases.items():
            with self.assertRaises(state.StateError) as caught:
                clean({"text": "x", field: value})
            self.assertTrue(str(caught.exception).startswith(field), str(caught.exception))
        for field, value in (("size", "many"), ("weight", "0"), ("weight", "3.5"), ("weight", "-2"), ("on", "2026-02-30")):
            with self.assertRaises(state.StateError):
                clean({"text": "x", field: value})

    def test_a_refused_choice_lists_what_is_allowed(self):
        with self.assertRaises(state.StateError) as caught:
            clean({"text": "x", "color": "hot"})
        self.assertEqual(str(caught.exception), "color must be one of: warm, cold")
        with self.assertRaises(state.StateError) as caught:
            clean({"text": "x", "kinds": "gold"})
        self.assertEqual(str(caught.exception), "kinds takes any of: time, resources, reputation, money")
        with self.assertRaises(state.StateError) as caught:
            clean({"text": "x", "weight": "9"})
        self.assertEqual(str(caught.exception), "weight is a whole number from 1 to 5")

    def test_required_and_unknown_fields(self):
        with self.assertRaises(state.StateError) as caught:
            clean({"color": "warm"})
        self.assertEqual(str(caught.exception), "text is required")
        with self.assertRaises(state.StateError):
            clean({"text": "   "})
        with self.assertRaises(state.StateError) as caught:
            clean({"text": "x", "colour": "warm", "abc": "1"})
        self.assertIn("unknown field: abc, colour", str(caught.exception))
        self.assertIn("text, color, kinds", str(caught.exception))

    def test_a_change_may_leave_required_fields_alone(self):
        self.assertEqual(clean({"color": "cold"}, partial=True), {"color": "cold"})
        self.assertEqual(clean({}, partial=True), {})

    def test_a_mapping_of_table_keys_to_table_values(self):
        spec = {"shape": "map", "path": "x", "keys": "currencies", "values": "sources"}
        self.assertEqual(ledger.clean_map(spec, {"time": "warm", "money": "cold"}, SHARED), {"time": "warm", "money": "cold"})
        with self.assertRaises(state.StateError) as caught:
            ledger.clean_map(spec, {"gold": "warm"}, SHARED)
        self.assertIn("time, resources, reputation, money", str(caught.exception))
        with self.assertRaises(state.StateError) as caught:
            ledger.clean_map(spec, {"time": "hot"}, SHARED)
        self.assertEqual(str(caught.exception), "time must be one of: warm, cold")


class PlaceTest(unittest.TestCase):
    def test_a_path_may_belong_to_a_lead(self):
        self.assertEqual(ledger.place({"path": "demo.notes"}), "demo.notes")
        self.assertEqual(ledger.place({"path": "demo.notes"}, "L1"), "demo.notes")
        self.assertEqual(ledger.place({"path": "demo.{lead}.notes"}, "L3"), "demo.L3.notes")
        for lead in (None, ""):
            with self.assertRaises(state.StateError):
                ledger.place({"path": "demo.{lead}.notes"}, lead)

    def test_lists_and_objects_are_created_when_first_needed(self):
        data = state.new_state()
        rows = ledger.rows_at(data, "demo.notes")
        rows.append(1)
        self.assertIs(ledger.rows_at(data, "demo.notes"), rows)
        node = ledger.node_at(data, "demo.card")
        node["a"] = 1
        self.assertIs(ledger.node_at(data, "demo.card"), node)
        with self.assertRaises(state.StateError):
            ledger.rows_at(data, "demo.card")
        with self.assertRaises(state.StateError):
            ledger.node_at(data, "demo.notes")


class RecordsTest(unittest.TestCase):
    def test_ids_grow_and_the_id_comes_first(self):
        rows = []
        first = ledger.add(rows, "N", {"text": "a"}, TODAY)
        second = ledger.add(rows, "N", {"text": "b"}, TODAY)
        self.assertEqual((first["id"], second["id"]), ("N1", "N2"))
        self.assertEqual(list(first), ["id", "text", "created"])
        self.assertEqual(first["created"], TODAY)
        rows.remove(first)
        self.assertEqual(ledger.add(rows, "N", {"text": "c"}, TODAY)["id"], "N3", "an id is never used twice")

    def test_find_and_change(self):
        rows = [{"id": "N1", "text": "a"}, {"id": "N2", "text": "b"}]
        self.assertEqual(ledger.find(rows, "N2")["text"], "b")
        with self.assertRaises(state.StateError):
            ledger.find(rows, "N3")
        changed = ledger.change(rows[0], {"text": "z"}, TODAY)
        self.assertEqual(changed, {"id": "N1", "text": "z", "updated": TODAY})


class LeadTest(unittest.TestCase):
    def setUp(self):
        self.data = venture()
        self.lead = ledger.lead_of(self.data, "L1")

    def test_a_lead_starts_at_the_first_stage(self):
        self.assertEqual(self.lead["stage"], "listed")
        self.assertEqual(self.lead["history"], [{"stage": "listed", "date": "2026-11-01"}])
        self.assertEqual([lead["id"] for lead in self.data["leads"]], ["L1", "L2", "L3"])
        with self.assertRaises(state.StateError):
            ledger.lead_of(self.data, "L4")
        with self.assertRaises(state.StateError):
            ledger.lead_of(state.new_state(), "L1")

    def test_moving_keeps_the_path(self):
        ledger.move(self.lead, SHARED, "talked", "2026-11-05")
        ledger.move(self.lead, SHARED, "deal", "2026-11-20", basis="signed")
        self.assertEqual(self.lead["stage"], "deal")
        self.assertEqual(self.lead["deal_basis"], "signed")
        self.assertEqual([step["stage"] for step in self.lead["history"]], ["listed", "talked", "deal"])
        self.assertEqual(self.lead["history"][-1]["date"], "2026-11-20")
        for stage, basis in (("won", None), ("deal", "handshake")):
            with self.assertRaises(state.StateError):
                ledger.move(self.lead, SHARED, stage, TODAY, basis=basis)
        self.assertEqual(len(self.lead["history"]), 3, "a refused move changes nothing")

    def test_a_move_without_a_basis_keeps_the_old_one(self):
        ledger.move(self.lead, SHARED, "deal", "2026-11-20", basis="loi")
        ledger.move(self.lead, SHARED, "onboarded", "2026-11-25")
        self.assertEqual(self.lead["deal_basis"], "loi")

    def test_the_next_step_needs_words_and_a_date(self):
        ledger.set_next(self.lead, " send the summary ", "2026-12-03")
        self.assertEqual(self.lead["next_step"], {"text": "send the summary", "due": "2026-12-03"})
        for text, due in (("  ", "2026-12-03"), ("call", "soon"), ("call", "2026-13-01")):
            with self.assertRaises(state.StateError):
                ledger.set_next(self.lead, text, due)

    def test_stopping_keeps_the_reason_and_where_it_happened(self):
        ledger.move(self.lead, SHARED, "talked", "2026-11-05")
        ledger.set_next(self.lead, "call", "2026-12-03")
        ledger.stop(self.lead, SHARED, "deferred", "timing", TODAY, revisit="2027-03-01", note="budget cycle")
        self.assertEqual(self.lead["stopped"], {"kind": "deferred", "reason": "timing", "date": TODAY,
                                                "at_stage": "talked", "revisit": "2027-03-01", "note": "budget cycle"})
        self.assertNotIn("next_step", self.lead)
        ledger.stop(self.lead, SHARED, "released", "product", TODAY)
        self.assertEqual(self.lead["stopped"], {"kind": "released", "reason": "product", "date": TODAY, "at_stage": "talked"})
        for kind, reason, revisit in (("paused", "timing", None), ("released", "mood", None), ("deferred", "timing", "later")):
            with self.assertRaises(state.StateError):
                ledger.stop(self.lead, SHARED, kind, reason, TODAY, revisit=revisit)

    def test_moving_a_stopped_lead_reopens_it(self):
        ledger.stop(self.lead, SHARED, "deferred", "timing", TODAY)
        self.assertFalse(ledger.is_open(self.lead, SHARED))
        ledger.move(self.lead, SHARED, "contacted", TODAY)
        self.assertNotIn("stopped", self.lead)
        self.assertTrue(ledger.is_open(self.lead, SHARED))

    def test_open_until_stopped_or_past_the_sale(self):
        self.assertTrue(ledger.is_open(self.lead, SHARED))
        ledger.move(self.lead, SHARED, "deal", TODAY, basis="paid")
        self.assertTrue(ledger.is_open(self.lead, SHARED))
        ledger.move(self.lead, SHARED, "onboarded", TODAY)
        self.assertFalse(ledger.is_open(self.lead, SHARED))
        self.assertEqual(ledger.phase_of(SHARED, "listed"), "pre")
        self.assertEqual(ledger.phase_of(SHARED, "pov"), "sale")
        self.assertEqual(ledger.phase_of(SHARED, "onboarded"), "post")

    def test_the_furthest_stage_survives_a_step_back(self):
        self.assertEqual(ledger.furthest(self.lead, SHARED), 0)
        ledger.move(self.lead, SHARED, "pov", TODAY)
        ledger.move(self.lead, SHARED, "talked", TODAY)
        ledger.move(self.lead, SHARED, "talked", TODAY)
        self.assertEqual(ledger.furthest(self.lead, SHARED), 5)
        self.assertEqual(ledger.path_of(self.lead), ["listed", "pov", "talked"])

    def test_only_a_signature_or_a_payment_makes_a_deal(self):
        self.assertFalse(ledger.deal_counts(self.lead, SHARED))
        ledger.move(self.lead, SHARED, "pov", TODAY, basis="signed")
        self.assertFalse(ledger.deal_counts(self.lead, SHARED), "a signed Proof of Value is not a deal")
        ledger.move(self.lead, SHARED, "deal", TODAY)
        self.assertTrue(ledger.deal_counts(self.lead, SHARED))
        for basis, counts in (("paid", True), ("loi", False), ("verbal", False)):
            self.lead["deal_basis"] = basis
            self.assertEqual(ledger.deal_counts(self.lead, SHARED), counts, basis)
        del self.lead["deal_basis"]
        self.assertFalse(ledger.deal_counts(self.lead, SHARED), "a deal that rests on nothing is not counted")
        self.lead["deal_basis"] = "paid"
        ledger.move(self.lead, SHARED, "onboarded", TODAY)
        self.assertTrue(ledger.deal_counts(self.lead, SHARED))

    def test_the_view_holds_what_the_rules_ask_about(self):
        ledger.move(self.lead, SHARED, "talked", "2026-11-21")
        ledger.new_conversation(self.data, SHARED, {"lead": "L1", "date": "2026-11-21", "with": "CTO", "signs": ["time", "money"]}, TODAY)
        ledger.new_conversation(self.data, SHARED, {"lead": "L1", "date": "2026-11-28", "with": "CTO", "signs": ["time"]}, TODAY)
        ledger.new_conversation(self.data, SHARED, {"lead": "L2", "date": "2026-11-28", "with": "owner", "signs": ["reputation"]}, TODAY)
        ledger.new_action(self.data, SHARED, {"lead": "L1", "date": "2026-11-21", "kind": "call"}, TODAY)
        view = ledger.lead_view(self.data, SHARED, self.lead, TODAY)
        self.assertEqual((view["open"], view["phase"], view["days_in_stage"]), (True, "sale", 10))
        self.assertEqual((view["has_next"], view["overdue"]), (False, False))
        self.assertEqual((view["conversations"], view["actions"], view["signs"]), (2, 1, ["money", "time"]))
        self.assertEqual((view["name"], view["deal_counts"]), ("Acme", False))
        self.assertNotIn("open", self.lead, "the view is a copy")
        self.assertNotIn("beyond_name", view)

    def test_the_view_names_what_puts_a_lead_beyond_scope(self):
        self.lead["beyond"] = "government"
        view = ledger.lead_view(self.data, SHARED, self.lead, TODAY)
        self.assertEqual(view["beyond_name"]["en"], "A government body")

    def test_overdue_starts_the_day_after(self):
        ledger.set_next(self.lead, "call", TODAY)
        view = ledger.lead_view(self.data, SHARED, self.lead, TODAY)
        self.assertEqual((view["has_next"], view["overdue"]), (True, False))
        self.assertTrue(ledger.lead_view(self.data, SHARED, self.lead, "2026-12-02")["overdue"])
        self.assertFalse(ledger.lead_view(self.data, SHARED, self.lead, "2026-11-30")["overdue"])


class LogTest(unittest.TestCase):
    def setUp(self):
        self.data = venture()
        ledger.move(ledger.lead_of(self.data, "L1"), SHARED, "talked", "2026-11-05")
        for record in ({"lead": "L1", "date": "2026-11-05", "kind": "call", "minutes": Decimal("45"), "cost": Decimal("120.5"), "who": "dana"},
                       {"lead": "L1", "date": "2026-11-06", "kind": "followup", "minutes": Decimal("15"), "who": "dana"},
                       {"lead": "L2", "date": "2026-11-06", "kind": "call", "minutes": Decimal("30"), "who": "omer"},
                       {"lead": "L3", "date": "2026-11-07", "kind": "research", "who": "omer"},
                       {"date": "2026-11-07", "kind": "other", "minutes": Decimal("20"), "phase": "pre"}):
            ledger.new_action(self.data, SHARED, record, TODAY)

    def test_a_conversation_takes_channel_and_source_from_its_lead(self):
        talk = ledger.new_conversation(self.data, SHARED, {"lead": "L2", "date": TODAY, "with": "owner"}, TODAY)
        self.assertEqual((talk["id"], talk["channel"], talk["source"]), ("C1", "warm_contacts", "warm"))
        own = ledger.new_conversation(self.data, SHARED, {"lead": "L2", "date": TODAY, "with": "owner", "channel": "event", "source": "cold"}, TODAY)
        self.assertEqual((own["id"], own["channel"], own["source"]), ("C2", "event", "cold"))
        free = ledger.new_conversation(self.data, SHARED, {"date": TODAY, "with": "a founder"}, TODAY)
        self.assertNotIn("channel", free)
        with self.assertRaises(state.StateError):
            ledger.new_conversation(self.data, SHARED, {"lead": "L9", "date": TODAY, "with": "x"}, TODAY)

    def test_an_action_is_stamped_with_the_leads_stage_at_that_moment(self):
        actions = self.data["actions"]
        self.assertEqual((actions[0]["id"], actions[0]["stage"], actions[0]["phase"]), ("A1", "talked", "sale"))
        self.assertEqual((actions[2]["stage"], actions[2]["phase"]), ("listed", "pre"))
        self.assertEqual(actions[4]["phase"], "pre")
        self.assertNotIn("stage", actions[4])
        ledger.move(ledger.lead_of(self.data, "L1"), SHARED, "deal", TODAY, basis="paid")
        self.assertEqual(actions[0]["stage"], "talked", "a later move does not rewrite the log")

    def test_effort_by_each_field(self):
        by_lead = ledger.effort(self.data, "lead")
        self.assertEqual([(g["key"], g["count"], g["minutes"], g["cost"], g["unmeasured"]) for g in by_lead],
                         [("L1", 2, Decimal("60"), Decimal("120.5"), 0), ("L2", 1, Decimal("30"), Decimal("0"), 0),
                          (None, 1, Decimal("20"), Decimal("0"), 0), ("L3", 1, Decimal("0"), Decimal("0"), 1)])
        self.assertEqual([(g["key"], g["minutes"]) for g in ledger.effort(self.data, "phase")],
                         [("sale", Decimal("60")), ("pre", Decimal("50"))])
        self.assertEqual([(g["key"], g["count"]) for g in ledger.effort(self.data, "kind")],
                         [("call", 2), ("other", 1), ("followup", 1), ("research", 1)])
        self.assertEqual([(g["key"], g["minutes"]) for g in ledger.effort(self.data, "channel")],
                         [("event", Decimal("60")), ("warm_contacts", Decimal("30")), (None, Decimal("20"))])
        self.assertEqual([(g["key"], g["minutes"], g["unmeasured"]) for g in ledger.effort(self.data, "who")],
                         [("dana", Decimal("60"), 0), ("omer", Decimal("30"), 1), (None, Decimal("20"), 0)])
        self.assertEqual([g["key"] for g in ledger.effort(self.data, "stage")], ["talked", "listed", None])
        self.assertEqual(ledger.effort(state.new_state(), "lead"), [])
        with self.assertRaises(state.StateError):
            ledger.effort(self.data, "mood")

    def test_ties_in_minutes_go_to_the_larger_count_then_by_name(self):
        data = venture()
        for lead, minutes in (("L2", "10"), ("L1", "5"), ("L1", "5"), ("L3", "10")):
            ledger.new_action(data, SHARED, {"lead": lead, "date": TODAY, "kind": "call", "minutes": Decimal(minutes)}, TODAY)
        self.assertEqual([g["key"] for g in ledger.effort(data, "lead")], ["L1", "L2", "L3"])

    def test_what_a_set_of_leads_took(self):
        self.assertEqual(ledger.spend(self.data, ["L1", "L2"]),
                         {"minutes": Decimal("90"), "cost": Decimal("120.5"), "total": None})
        priced = ledger.spend(self.data, ["L1"], hour_cost="200")
        self.assertEqual(priced["total"], Decimal("320.5"))
        self.assertEqual(ledger.spend(self.data, ["L1"], hour_cost=0)["total"], Decimal("120.5"))
        self.assertEqual(ledger.spend(self.data, [], hour_cost="200"),
                         {"minutes": Decimal("0"), "cost": Decimal("0"), "total": Decimal("0")})
        self.assertEqual(ledger.spend(self.data, ["L3"])["minutes"], Decimal("0"))


class FunnelTest(unittest.TestCase):
    def setUp(self):
        self.data = venture()
        one, two, three = self.data["leads"]
        for stage in ("contacted", "talked", "qualified", "pov"):
            ledger.move(one, SHARED, stage, TODAY)
        ledger.move(one, SHARED, "deal", TODAY, basis="signed")
        for stage in ("contacted", "talked"):
            ledger.move(two, SHARED, stage, TODAY)
        ledger.stop(two, SHARED, "released", "budget", TODAY)
        ledger.move(three, SHARED, "contacted", TODAY)

    def test_counts_per_stage(self):
        rows = {row["stage"]: row for row in ledger.reached(self.data, SHARED)}
        self.assertEqual([row["stage"] for row in ledger.reached(self.data, SHARED)], ledger.stage_ids(SHARED))
        self.assertEqual([rows[stage]["reached"] for stage in ledger.stage_ids(SHARED)], [3, 3, 2, 2, 1, 1, 1, 0])
        self.assertEqual((rows["contacted"]["now"], rows["talked"]["now"], rows["deal"]["now"]), (1, 0, 1))
        self.assertEqual((rows["talked"]["stopped"], rows["talked"]["reasons"]), (1, {"budget": 1}))
        self.assertEqual((rows["deal"]["stopped"], rows["deal"]["reasons"]), (0, {}))

    def test_reasons_are_counted_per_stage(self):
        ledger.stop(self.data["leads"][2], SHARED, "deferred", "timing", TODAY)
        extra = ledger.new_lead(self.data, SHARED, {"name": "Dune", "customer_type": "sme", "channel": "event", "source": "cold"}, TODAY)
        ledger.move(extra, SHARED, "contacted", TODAY)
        ledger.stop(extra, SHARED, "released", "timing", TODAY)
        rows = {row["stage"]: row for row in ledger.reached(self.data, SHARED)}
        self.assertEqual(rows["contacted"]["reasons"], {"timing": 2})
        self.assertEqual((rows["contacted"]["stopped"], rows["contacted"]["now"]), (2, 0))

    def test_paths_of_the_leads_that_became_a_deal(self):
        self.assertEqual(ledger.paths(self.data, SHARED),
                         [{"path": ["listed", "contacted", "talked", "qualified", "pov", "deal"], "deals": 1}])
        for name in ("Echo", "Flux"):
            lead = ledger.new_lead(self.data, SHARED, {"name": name, "customer_type": "sme", "channel": "event", "source": "cold"}, TODAY)
            ledger.move(lead, SHARED, "talked", TODAY)
            ledger.move(lead, SHARED, "deal", TODAY, basis="paid")
        loi = ledger.new_lead(self.data, SHARED, {"name": "Gust", "customer_type": "sme", "channel": "event", "source": "cold"}, TODAY)
        ledger.move(loi, SHARED, "deal", TODAY, basis="loi")
        short = ledger.new_lead(self.data, SHARED, {"name": "Hale", "customer_type": "sme", "channel": "event", "source": "cold"}, TODAY)
        ledger.move(short, SHARED, "contacted", TODAY)
        ledger.move(short, SHARED, "deal", TODAY, basis="paid")
        found = ledger.paths(self.data, SHARED)
        self.assertEqual(found[0], {"path": ["listed", "talked", "deal"], "deals": 2})
        self.assertEqual([row["deals"] for row in found], [2, 1, 1], "a letter of intent is not a deal")
        self.assertEqual(found[1]["path"], ["listed", "contacted", "deal"], "paths that are as common come in a fixed order")
        self.assertEqual(ledger.paths(state.new_state(), SHARED), [])


class SpecProblemsTest(unittest.TestCase):
    def test_the_shared_specs_are_sound(self):
        self.assertEqual(ledger.problems(SHARED["records"], SHARED, "shared"), [])
        self.assertEqual(ledger.problems({"note": SPEC}, SHARED, "demo"), [])
        self.assertEqual((LEAD["prefix"], TALK["prefix"], ACTION["prefix"]), ("L", "C", "A"))

    def test_each_kind_of_fault_is_named(self):
        def faults(change):
            spec = copy.deepcopy(SPEC)
            change(spec)
            return ledger.problems({"note": spec}, SHARED, "demo")

        self.assertEqual(faults(lambda spec: spec.update(shape="tree")), ["record note in demo has no shape or no path"])
        self.assertEqual(faults(lambda spec: spec.pop("path")), ["record note in demo has no shape or no path"])
        self.assertEqual(faults(lambda spec: spec.pop("prefix")), ["record note in demo has no id prefix"])
        self.assertEqual(faults(lambda spec: spec.update(fields={})), ["record note in demo has no fields"])
        self.assertEqual(faults(lambda spec: spec.update(stdin="body")),
                         ["record note in demo reads a field from standard input that it does not have"])
        self.assertEqual(faults(lambda spec: spec.update(stdin="text")), [])
        self.assertEqual(faults(lambda spec: spec["fields"]["text"].update(length=5, colour=1)),
                         ["record note in demo field text has an unknown rule: colour, length"])
        self.assertEqual(faults(lambda spec: spec["fields"]["color"].update(choice="colors")),
                         ["record note in demo field color points at a table that does not exist"])
        self.assertEqual(faults(lambda spec: spec["fields"]["kinds"].update(choices="coins")),
                         ["record note in demo field kinds points at a table that does not exist"])

    def test_single_and_map_shapes(self):
        single = {"shape": "single", "path": "x.{lead}", "fields": {"a": {}}}
        self.assertEqual(ledger.problems({"card": single}, SHARED, "demo"), [])
        good = {"shape": "map", "path": "x", "keys": "currencies", "values": "sources"}
        self.assertEqual(ledger.problems({"marks": good}, SHARED, "demo"), [])
        for key in ("keys", "values"):
            bad = dict(good, **{key: "nothing"})
            self.assertEqual(ledger.problems({"marks": bad}, SHARED, "demo"),
                             ["record marks in demo points at a table that does not exist"])
            self.assertEqual(ledger.problems({"marks": {k: v for k, v in good.items() if k != key}}, SHARED, "demo"),
                             ["record marks in demo points at a table that does not exist"])


if __name__ == "__main__":
    unittest.main()
