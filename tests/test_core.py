import os
import tempfile
import unittest
from decimal import Decimal

from helpers import interview, money, state, text


class MoneyTest(unittest.TestCase):
    def test_reads_numbers_exactly(self):
        self.assertEqual(money.D("1,200.50"), Decimal("1200.50"))
        self.assertEqual(money.D(0.1) + money.D(0.2), Decimal("0.3"))
        self.assertEqual(money.D(7), Decimal(7))

    def test_refuses_what_is_not_a_number(self):
        for bad in (None, True, "abc", "", "NaN", "Infinity", [], {}):
            with self.assertRaises(money.NotANumber):
                money.D(bad)

    def test_positive(self):
        self.assertEqual(money.positive("3"), Decimal(3))
        self.assertIsNone(money.positive(0))
        self.assertIsNone(money.positive(-1))
        self.assertIsNone(money.positive("x"))

    def test_out_and_plain(self):
        self.assertEqual(money.out(Decimal("12.005")), 12.01)
        self.assertEqual(money.out(Decimal("12.00")), 12)
        self.assertIsNone(money.out(None))
        self.assertEqual(money.plain(Decimal("1E+3")), "1000")
        self.assertEqual(money.plain(Decimal("2.50")), "2.5")
        self.assertEqual(money.quantize(Decimal("1.005")), Decimal("1.01"))
        self.assertEqual(money.quantize(Decimal("1.0049"), 3), Decimal("1.005"))


class StateTest(unittest.TestCase):
    def test_round_trip_keeps_numbers(self):
        data = state.new_state()
        state.put(data, "pricing.basis.engagement_months", 24)
        state.put(data, "pricing.cost.target_margin.value", Decimal("0.6"))
        again = state.loads(state.dumps(data))
        self.assertEqual(state.get(again, "pricing.basis.engagement_months"), 24)
        self.assertEqual(state.get(again, "pricing.cost.target_margin.value"), Decimal("0.6"))

    def test_refuses_other_documents(self):
        for bad in ("[]", "{}", '{"schema": "other"}', "not json"):
            with self.assertRaises(state.StateError):
                state.loads(bad)

    def test_get_and_put(self):
        data = state.new_state()
        self.assertIsNone(state.get(data, "pricing.missing.deeper"))
        self.assertEqual(state.get(data, "a.b", 5), 5)
        state.put(data, "venture.name", "X")
        self.assertEqual(data["venture"]["name"], "X")

    def test_save_is_whole_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "venture.json")
            state.save(path, state.new_state())
            self.assertEqual(state.load(path)["schema"], state.SCHEMA)
            self.assertEqual(os.listdir(folder), ["venture.json"])

    def test_the_file_is_readable_by_a_person(self):
        data = state.new_state()
        state.put(data, "venture.name", "מיזם")
        text = state.dumps(data)
        self.assertTrue(text.startswith('{\n  "schema": "bizdev-cbo/venture@1",\n  "venture": {\n    "name": "מיזם"'))
        self.assertTrue(text.endswith("}\n"))

    def test_a_value_is_never_replaced_by_a_deeper_path(self):
        data = state.new_state()
        state.put(data, "venture.name", "X")
        with self.assertRaises(state.StateError):
            state.put(data, "venture.name.first", "Y")
        self.assertEqual(data["venture"]["name"], "X")

    def test_dates(self):
        self.assertTrue(state.is_date("2026-11-26"))
        for bad in ("26/11/2026", "", None, 20261126, "2026-13-01", "2026-02-30", "2026-11-26T10:00"):
            self.assertFalse(state.is_date(bad))


class SharedListsTest(unittest.TestCase):
    def test_a_skill_keeps_its_own_section(self):
        data = state.new_state()
        own = state.section(data, "calls")
        own["answers"] = {}
        self.assertIs(state.section(data, "calls"), own)
        data["broken"] = []
        with self.assertRaises(state.StateError):
            state.section(data, "broken")

    def test_the_three_shared_lists(self):
        data = state.new_state()
        self.assertEqual(state.LISTS, ("leads", "conversations", "actions"))
        leads = state.records(data, "leads")
        leads.append({"id": "L1"})
        self.assertIs(state.records(data, "leads"), leads)
        with self.assertRaises(state.StateError):
            state.records(data, "notes")
        data["actions"] = {}
        with self.assertRaises(state.StateError):
            state.records(data, "actions")

    def test_a_file_whose_shared_list_is_not_a_list_is_refused(self):
        for name in state.LISTS:
            with self.assertRaises(state.StateError):
                state.loads('{"schema": "bizdev-cbo/venture@1", "%s": {}}' % name)
        loaded = state.loads('{"schema": "bizdev-cbo/venture@1", "leads": [{"id": "L1"}]}')
        self.assertEqual(loaded["leads"], [{"id": "L1"}])
        self.assertNotIn("actions", loaded, "a list is created when it is first needed, not on reading")

    def test_the_next_id_is_above_every_id_in_use(self):
        self.assertEqual(state.next_id([], "L"), "L1")
        self.assertEqual(state.next_id([{"id": "L1"}, {"id": "L7"}, {"id": "L3"}], "L"), "L8")
        self.assertEqual(state.next_id([{"id": "L7"}, {"id": "N2"}], "N"), "N3", "another list's ids do not count")
        self.assertEqual(state.next_id([{"id": "Nx"}, {"id": "N"}, {"name": "no id"}, {"id": 4}], "N"), "N1")
        self.assertEqual(state.next_id([{"id": "AB12"}], "AB"), "AB13")

    def test_days_between_two_dates(self):
        self.assertEqual(state.days_between("2026-11-21", "2026-12-01"), 10)
        self.assertEqual(state.days_between("2026-12-01", "2026-12-01"), 0)
        self.assertEqual(state.days_between("2026-12-01", "2026-11-30"), -1)
        self.assertIsNone(state.days_between("2026-11-21", "soon"))
        self.assertIsNone(state.days_between("soon", "2026-12-01"))
        self.assertIsNone(state.days_between(None, None))

    def test_a_date_some_days_away(self):
        self.assertEqual(state.shift("2026-12-01", 7), "2026-12-08")
        self.assertEqual(state.shift("2026-12-28", 7), "2027-01-04")
        self.assertEqual(state.shift("2026-12-01", 0), "2026-12-01")
        self.assertEqual(state.shift("2026-12-01", -1), "2026-11-30")


class InterviewTest(unittest.TestCase):
    BANK = [
        {"id": "A", "level": 1},
        {"id": "B", "level": 2},
        {"id": "C", "level": 1, "when": [{"path": "venture.kind", "op": "eq", "value": "hw"}]},
        {"id": "D", "level": 3},
        {"id": "E", "level": 1},
    ]

    def plan(self, data, **options):
        return interview.plan(self.BANK, data, "pricing.answers", **options)

    def test_mandatory_first_and_three_a_round(self):
        result = self.plan(state.new_state(), depth="deep")
        self.assertEqual(result["status"], "ask")
        self.assertEqual([q["id"] for q in result["next"]], ["A", "E", "B"])
        self.assertEqual((result["open_must"], result["open"], result["answered"], result["in_scope"]), (2, 4, 0, 4))
        self.assertEqual(interview.DEPTHS, {"quick": 1, "standard": 2, "deep": 3})

    def test_relevance(self):
        data = state.new_state()
        state.put(data, "venture.kind", "hw")
        self.assertIn("C", [q["id"] for q in self.plan(data)["next"]])
        self.assertEqual(self.plan(state.new_state(), depth="quick")["in_scope"], 2)

    def test_status_moves_to_ready(self):
        data = state.new_state()
        state.put(data, "pricing.answers", {"A": {"text": "x"}, "E": {"skipped": True}})
        self.assertEqual(self.plan(data)["status"], "run_and_ask")
        self.assertEqual((self.plan(data)["answered"], self.plan(data)["open"]), (2, 1))
        self.assertEqual(self.plan(data, depth="quick")["status"], "ready")
        state.put(data, "pricing.answers.B", {"text": "y"})
        self.assertEqual(self.plan(data)["status"], "ready")

    def test_operators(self):
        data = {"a": {"b": 1, "c": ""}}
        self.assertTrue(interview.holds({"path": "a.b", "op": "exists"}, data))
        self.assertTrue(interview.holds({"path": "a.c", "op": "missing"}, data))
        self.assertTrue(interview.holds({"path": "a.b", "op": "in", "value": [1, 2]}, data))
        self.assertFalse(interview.holds({"path": "a.b", "op": "eq", "value": 2}, data))
        with self.assertRaises(ValueError):
            interview.holds({"path": "a.b", "op": "like"}, data)
        with self.assertRaises(ValueError):
            interview.plan([], data, "x", depth="endless")


class TextTest(unittest.TestCase):
    def test_status_is_the_worst_severity(self):
        note, ask, stop = (text.finding("x", level) for level in text.SEVERITIES)
        self.assertEqual(text.status_of([]), "ok")
        self.assertEqual(text.status_of([note]), "ok")
        self.assertEqual(text.status_of([note, ask]), "ask")
        self.assertEqual(text.status_of([ask, stop]), "stop")
        self.assertEqual([text.exit_code(s) for s in ("ok", "ask", "stop")], [0, 1, 2])
        with self.assertRaises(ValueError):
            text.finding("x", "panic")

    def test_strings(self):
        strings = text.Strings({"finding.x": {"he": "שלום {id}", "en": "hello {id}"}})
        self.assertEqual(strings.t("finding.x", "en", id="a"), "hello a")
        rendered = strings.render([text.finding("x", "ask", id="b")], "he")
        self.assertEqual(rendered[0]["text"], "שלום b")
        with self.assertRaises(KeyError):
            strings.t("missing")


if __name__ == "__main__":
    unittest.main()
