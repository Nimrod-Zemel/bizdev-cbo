"""Rules as data: conditions over a record and the findings they raise."""

import unittest

from helpers import codes, rules

RECORD = {"name": "Acme", "stage": "pov", "days": 10, "due": "2026-12-01", "tags": [], "paid": False, "signs": ["time", "money"],
          "zero": 0, "deal": {"basis": "loi", "size": "2500.50"}, "text": "ten"}
TODAY = "2026-12-01"


def holds(path, op, value=None, today=TODAY):
    condition = {"path": path, "op": op}
    if value is not None:
        condition["value"] = value
    return rules.holds(condition, RECORD, today)


class HoldsTest(unittest.TestCase):
    def test_presence(self):
        self.assertTrue(holds("name", "exists"))
        self.assertTrue(holds("deal.basis", "exists"))
        self.assertFalse(holds("tags", "exists"), "an empty list is nothing")
        self.assertFalse(holds("nobody", "exists"))
        self.assertFalse(holds("deal.nobody", "exists"))
        self.assertTrue(holds("tags", "missing"))
        self.assertTrue(holds("nobody", "missing"))
        self.assertFalse(holds("name", "missing"))

    def test_false_and_zero_are_values(self):
        self.assertTrue(holds("paid", "exists"))
        self.assertTrue(holds("zero", "exists"))
        self.assertFalse(holds("paid", "missing"))

    def test_equality(self):
        self.assertTrue(holds("stage", "eq", "pov"))
        self.assertFalse(holds("stage", "eq", "deal"))
        self.assertTrue(holds("stage", "ne", "deal"))
        self.assertFalse(holds("stage", "ne", "pov"))
        self.assertTrue(rules.holds({"path": "paid", "op": "eq", "value": False}, RECORD))
        self.assertTrue(rules.holds({"path": "nobody", "op": "eq", "value": None}, RECORD))
        self.assertTrue(holds("stage", "in", ["pov", "deal"]))
        self.assertFalse(holds("stage", "in", ["listed"]))

    def test_a_list_has_a_value(self):
        self.assertTrue(holds("signs", "has", "money"))
        self.assertFalse(holds("signs", "has", "reputation"))
        self.assertFalse(holds("tags", "has", "money"))
        self.assertFalse(holds("nobody", "has", "money"))
        self.assertFalse(holds("name", "has", "Acme"), "a word is not a list")
        self.assertFalse(holds("name", "has", "c"), "and a letter of it is not an item")

    def test_a_field_is_compared_with_another_field_of_the_record(self):
        record = {"days": 15, "limit": 14, "stage": "pov", "was": "pov"}
        over = {"path": "days", "op": "gt", "value_path": "limit"}
        self.assertTrue(rules.holds(over, record))
        self.assertFalse(rules.holds(over, dict(record, days=14)))
        self.assertFalse(rules.holds(over, {"days": 15}), "no limit was set, so nothing is over it")
        self.assertTrue(rules.holds({"path": "stage", "op": "eq", "value_path": "was"}, record))
        self.assertFalse(rules.holds({"path": "stage", "op": "ne", "value_path": "was"}, record))
        self.assertEqual(rules.problems([{"code": "a", "severity": "ask", "when": [over]}], "t"), [])

    def test_order_at_the_boundary(self):
        self.assertFalse(holds("days", "lt", 10))
        self.assertTrue(holds("days", "lt", 11))
        self.assertTrue(holds("days", "lte", 10))
        self.assertFalse(holds("days", "lte", 9))
        self.assertFalse(holds("days", "gt", 10))
        self.assertTrue(holds("days", "gt", 9))
        self.assertTrue(holds("days", "gte", 10))
        self.assertFalse(holds("days", "gte", 11))

    def test_order_reads_numbers_exactly_and_refuses_the_rest(self):
        self.assertTrue(holds("deal.size", "gt", "2500.49"))
        self.assertFalse(holds("deal.size", "gt", "2500.50"))
        for op in ("lt", "lte", "gt", "gte"):
            self.assertFalse(holds("text", op, 5), "a word is not a number")
            self.assertFalse(holds("nobody", op, 5), "nothing is not a number")
            self.assertFalse(holds("paid", op, 5), "a yes or no is not a number")
            self.assertFalse(holds("days", op, "many"))
        self.assertFalse(rules.holds({"path": "days", "op": "gte", "value": True}, RECORD))

    def test_before_compares_a_date_with_today(self):
        self.assertFalse(holds("due", "before"), "due today is not overdue")
        self.assertTrue(holds("due", "before", today="2026-12-02"))
        self.assertFalse(holds("due", "before", today="2026-11-30"))
        self.assertFalse(holds("name", "before"), "not a date")
        self.assertFalse(holds("nobody", "before"))

    def test_before_falls_back_on_the_real_date(self):
        past = rules.holds({"path": "when", "op": "before"}, {"when": "2000-01-01"})
        future = rules.holds({"path": "when", "op": "before"}, {"when": "2999-01-01"})
        self.assertEqual((past, future), (True, False))

    def test_an_unknown_operator_is_an_error_never_a_quiet_no(self):
        with self.assertRaises(ValueError):
            holds("name", "matches", "A")
        with self.assertRaises(ValueError):
            holds("nobody", "matches", "A")


TABLE = [
    {"code": "no_due", "severity": "ask", "when": [{"path": "due", "op": "missing"}]},
    {"code": "stuck", "severity": "note", "params": {"name": "name", "days": "days", "basis": "deal.basis"},
     "when": [{"path": "stage", "op": "eq", "value": "pov"}, {"path": "days", "op": "gte", "value": 10}]},
    {"code": "overdue", "severity": "ask", "when": [{"path": "due", "op": "before"}]},
    {"code": "always", "severity": "stop"},
]


class CheckTest(unittest.TestCase):
    def test_findings_come_in_the_tables_order(self):
        found = rules.check(TABLE, RECORD, TODAY)
        self.assertEqual(codes(found), ["stuck", "always"])
        self.assertEqual(found[0]["severity"], "note")
        self.assertEqual(found[1]["severity"], "stop")

    def test_parameters_are_read_from_the_record(self):
        found = rules.check(TABLE, RECORD, TODAY)
        self.assertEqual(found[0]["params"], {"name": "Acme", "days": 10, "basis": "loi"})
        self.assertEqual(found[1]["params"], {})

    def test_every_condition_of_a_rule_must_hold(self):
        fresh = dict(RECORD, days=9)
        self.assertEqual(codes(rules.check(TABLE, fresh, TODAY)), ["always"])
        other = dict(RECORD, stage="deal")
        self.assertEqual(codes(rules.check(TABLE, other, TODAY)), ["always"])

    def test_the_date_reaches_the_conditions(self):
        self.assertEqual(codes(rules.check(TABLE, RECORD, "2026-12-05")), ["stuck", "overdue", "always"])
        self.assertEqual(codes(rules.check(TABLE, {"name": "x"}, TODAY)), ["no_due", "always"])


class ProblemsTest(unittest.TestCase):
    def test_a_sound_table_has_no_problems(self):
        self.assertEqual(rules.problems(TABLE, "lead"), [])
        self.assertEqual(rules.problems([], "empty"), [])

    def test_a_table_must_be_a_list(self):
        self.assertEqual(rules.problems({"code": "x"}, "lead"), ["rule table lead is not a list"])

    def test_each_kind_of_fault_is_named(self):
        broken = [
            {"code": "twice", "severity": "ask"},
            {"code": "twice", "severity": "ask"},
            {"code": "loud", "severity": "shout"},
            {"code": "no_path", "severity": "ask", "when": [{"op": "exists"}]},
            {"code": "bad_op", "severity": "ask", "when": [{"path": "a", "op": "like"}]},
            {"code": "no_value", "severity": "ask", "when": [{"path": "a", "op": "eq"}]},
            {"severity": "note"},
        ]
        found = rules.problems(broken, "lead")
        self.assertEqual(found, [
            "rule twice appears twice in lead",
            "rule loud in lead has an unknown severity",
            "rule no_path in lead has a broken condition",
            "rule bad_op in lead has a broken condition",
            "rule no_value in lead compares with nothing",
            "a rule in lead has no code",
        ])

    def test_presence_and_date_conditions_need_no_value(self):
        table = [{"code": "a", "severity": "ask", "when": [{"path": "x", "op": "exists"}, {"path": "x", "op": "missing"},
                                                             {"path": "x", "op": "before"}]},
                 {"code": "b", "severity": "ask", "when": [{"path": "x", "op": "eq", "value": None}]}]
        self.assertEqual(rules.problems(table, "t"), [])

    def test_a_row_meets_its_own_conditions(self):
        row = {"id": "stuck", "when": [{"path": "stage", "op": "eq", "value": "pov"}, {"path": "due", "op": "before"}]}
        self.assertFalse(rules.meets(row, RECORD, TODAY))
        self.assertTrue(rules.meets(row, RECORD, "2026-12-05"))
        self.assertFalse(rules.meets(row, dict(RECORD, stage="deal"), "2026-12-05"))
        self.assertTrue(rules.meets({"id": "always", "when": []}, RECORD, TODAY))

    def test_the_conditions_of_table_rows_are_checked_the_same_way(self):
        rows = [{"id": "sound", "when": [{"path": "a", "op": "exists"}, {"path": "a", "op": "eq", "value_path": "b"}]},
                {"id": "no_path", "when": [{"op": "exists"}]},
                {"id": "bad_op", "when": [{"path": "a", "op": "like"}, {"path": "a", "op": "gt"}]},
                {"id": "free", "when": []}]
        self.assertEqual(rules.row_problems(rows, "light"), ["row no_path in light has a broken condition",
                                                             "row bad_op in light has a broken condition",
                                                             "row bad_op in light compares with nothing"])
        self.assertEqual(rules.row_problems([], "light"), [])

    def test_the_operators_the_engine_knows(self):
        self.assertEqual(rules.OPERATORS, ("exists", "missing", "eq", "ne", "in", "has", "lt", "lte", "gt", "gte", "before"))


if __name__ == "__main__":
    unittest.main()
