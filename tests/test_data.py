"""The data files: the question bank, the rule tables and every string a person reads."""

import ast
import os
import re
import string
import unittest

from helpers import BANK, SCRIPTS, STRINGS, TABLES, calc, fixture, interview, read_text, state
from pincer_engine import doctor, handoff

ENGINE = os.path.join(SCRIPTS, "pincer_engine")
HEBREW = re.compile("[%s-%s]" % (chr(0x0590), chr(0x05FF)))
DASHES = tuple(chr(code) for code in (0x2013, 0x2014, 0x2015))
HARDWARE = ("hardware_sale", "hardware_lease", "hardware_service")
# Codes that are put together at run time: prefix in the source, full codes here.
BUILT = {"need_": ("need_lifetime_months", "need_engagement_months"),
         "pilot_": ("pilot_free", "pilot_below_cost", "pilot_paid")}


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def finding_calls():
    """Every finding(...) call in the engine: (code or prefix, is_exact, severity, keyword names)."""
    calls = []
    for name in ("calc.py", "handoff.py", "doctor.py", "report.py"):
        tree = ast.parse(read_text(os.path.join(ENGINE, name)))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "finding"):
                continue
            keywords = {keyword.arg for keyword in node.keywords}
            severity = node.args[1].value
            first = node.args[0]
            if isinstance(first, ast.Constant):
                calls.append((first.value, True, severity, keywords))
            elif isinstance(first, ast.IfExp):
                calls.append((first.body.value, True, severity, keywords))
                calls.append((first.orelse.value, True, severity, keywords))
            else:
                prefix = next(part.value for part in ast.walk(first) if isinstance(part, ast.Constant))
                calls.append((prefix, False, severity, keywords))
    return calls


def text_keys():
    """Every string key report.py asks for: exact keys and the prefixes it builds on."""
    exact, prefixes = set(), set()

    def collect(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            exact.add(node.value)
        elif isinstance(node, ast.BinOp) and isinstance(node.left, ast.Constant):
            prefixes.add(node.left.value)
        elif isinstance(node, ast.IfExp):
            collect(node.body)
            collect(node.orelse)
        else:
            raise AssertionError("a string key report.py builds in a way this test cannot follow")

    tree = ast.parse(read_text(os.path.join(ENGINE, "report.py")))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t" and node.args:
            collect(node.args[0])
    return exact, prefixes


class QuestionBankTest(unittest.TestCase):
    def test_every_question_is_complete_and_unique(self):
        ids = [question["id"] for question in BANK]
        self.assertEqual(len(ids), len(set(ids)))
        for question in BANK:
            self.assertIn(question["side"], ("profile", "cost", "value", "evidence", "decision"), question["id"])
            self.assertIn(question["level"], (1, 2, 3), question["id"])
            for key in ("he", "en", "why_he", "why_en", "feeds"):
                self.assertTrue(question[key].strip(), (question["id"], key))
            self.assertTrue(question["feeds"].split(".")[0] in ("venture", "pricing"), question["id"])
            self.assertTrue(HEBREW.search(question["he"]) and HEBREW.search(question["why_he"]), question["id"])
            self.assertFalse(HEBREW.search(question["en"] + question["why_en"]), question["id"])
            self.assertTrue(question["he"].rstrip().endswith("?"), question["id"])
            self.assertTrue(question["en"].rstrip().endswith("?"), question["id"])

    def test_every_side_is_interviewed(self):
        by_side = {}
        for question in BANK:
            by_side.setdefault(question["side"], []).append(question)
        for side, questions in by_side.items():
            self.assertTrue(any(q["level"] == 1 for q in questions), side)
        self.assertEqual(set(by_side), set(side for sides in handoff.SIDES.values() for side in sides))

    def test_conditions_can_be_evaluated(self):
        for question in BANK:
            for condition in question.get("when", []):
                self.assertIn(condition["op"], interview.OPERATORS, question["id"])
                interview.holds(condition, state.new_state())

    def test_set_hints_are_things_the_command_line_accepts(self):
        hinted = [question for question in BANK if question.get("set")]
        self.assertGreater(len(hinted), 8)
        for question in hinted:
            for pair in question["set"].split():
                path, separator, _ = pair.partition("=")
                self.assertTrue(separator and path.startswith(doctor.SETTABLE), question["id"])

    def test_hardware_questions_only_for_hardware(self):
        def asked(model):
            data = state.new_state()
            if model:
                state.put(data, "venture.business_model", model)
            return {q["id"] for q in BANK if interview.relevant(q, data)}

        plain = asked(None)
        self.assertFalse({q for q in plain if q.startswith("H")})
        self.assertEqual(asked("software"), plain)
        for model in HARDWARE:
            self.assertTrue({"H01", "H02", "H03", "H04"} <= asked(model), model)
        self.assertIn("H13", asked("hardware_sale"))
        self.assertNotIn("H13", asked("hardware_lease"))

    def test_pilot_questions_follow_a_defined_pilot(self):
        data = state.new_state()
        before = {q["id"] for q in BANK if interview.relevant(q, data)}
        state.put(data, "pricing.pilot.months", 6)
        after = {q["id"] for q in BANK if interview.relevant(q, data)}
        self.assertEqual(after - before, {"L02", "L03", "L04", "L06"})

    def test_hardware_question_per_hardware_cost_group(self):
        feeds_cost = sum(1 for q in BANK if q["id"].startswith("H") and q["side"] == "cost")
        hardware_only = [g for g, group in TABLES["cost_groups"].items() if group["tracks"] == ["hardware"]]
        self.assertGreaterEqual(feeds_cost, len(hardware_only))


class StringsTest(unittest.TestCase):
    def test_every_string_is_in_both_languages_with_the_same_blanks(self):
        for key, entry in STRINGS.table.items():
            self.assertEqual(sorted(entry), ["en", "he"], key)
            self.assertTrue(entry["he"].strip() and entry["en"].strip(), key)
            self.assertEqual(fields(entry["he"]), fields(entry["en"]), key)
            self.assertFalse(HEBREW.search(entry["en"]), key)

    def test_no_dashes_anywhere(self):
        texts = [entry[lang] for entry in STRINGS.table.values() for lang in ("he", "en")]
        texts += [question[key] for question in BANK for key in ("he", "en", "why_he", "why_en")]
        texts.append(read_text(os.path.join(os.path.dirname(SCRIPTS), "data", "tables.json")))
        for text in texts:
            for dash in DASHES:
                self.assertNotIn(dash, text)

    def test_hebrew_strings_open_with_hebrew(self):
        """Mixed Hebrew and English reads right to left only when the line opens with a Hebrew letter."""
        for key, entry in STRINGS.table.items():
            plain = re.sub(r"\{[^}]*\}", "", entry["he"])
            letters = [char for char in plain if char.isalpha()]
            if letters:
                self.assertTrue(HEBREW.match(letters[0]), "%s opens with %r" % (key, letters[0]))

    def test_every_finding_has_a_string_and_gets_the_blanks_it_needs(self):
        used = set()
        for code, exact, severity, keywords in finding_calls():
            self.assertIn(severity, ("note", "ask", "stop"), code)
            codes = [code] if exact else list(BUILT[code])
            for full in codes:
                used.add(full)
                key = "finding." + full
                self.assertTrue(key in STRINGS.table, "no text for finding %s" % full)
                needed = fields(STRINGS.table[key]["he"])
                if "group" in keywords and "name" not in keywords:
                    needed.discard("name")
                self.assertTrue(needed <= keywords, "%s needs %s, gets %s" % (full, needed, keywords))
        written = {key.split(".", 1)[1] for key in STRINGS.table if key.startswith("finding.")}
        self.assertEqual(written - used, set(), "strings for findings nothing raises")

    def test_every_report_string_exists_and_none_is_dead(self):
        exact, prefixes = text_keys()
        for key in exact:
            self.assertTrue(key in STRINGS.table, "report.py asks for a string that does not exist: %s" % key)
        families = {"unit.": calc.UNITS, "period.": calc.PERIODS, "holds.": handoff.HOLDS,
                    "position.": ("below_cost", "below_floor", "in_corridor", "above_ceiling"),
                    "finding.pilot_": tuple(code[len("pilot_"):] for code in BUILT["pilot_"])}
        for prefix in prefixes:
            self.assertTrue(prefix in families, prefix)
            for member in families[prefix]:
                self.assertTrue(prefix + member in STRINGS.table, prefix + member)
        reachable = set(exact) | {prefix + member for prefix, members in families.items() for member in members}
        for key in STRINGS.table:
            if not key.startswith("finding."):
                self.assertTrue(key in reachable, "string nothing prints: %s" % key)

    def test_every_finding_renders_in_both_languages(self):
        samples = {"id": "c1", "name": "Cloud", "other": "c2", "other_name": "Compute", "group": "usage",
                   "kind": "x", "type": "x", "who": "COO", "customer": "A", "expected": "cost", "got": "value",
                   "fields": "a, b", "detail": "x", "ids": "c1", "target": "v9", "number": "6000"}
        for key, entry in STRINGS.table.items():
            if key.startswith("finding."):
                for lang in ("he", "en"):
                    text = STRINGS.t(key, lang, **samples)
                    self.assertNotIn("{", text, key)


class TablesTest(unittest.TestCase):
    def test_business_models(self):
        self.assertEqual(sorted(TABLES["business_models"]), sorted(("software", "service") + HARDWARE))
        for name, model in TABLES["business_models"].items():
            self.assertIn(model["unit"], calc.UNITS, name)
            self.assertIn(model["period"], calc.PERIODS, name)
            self.assertEqual(model["track"], "hardware" if name in HARDWARE else "software", name)

    def test_cost_groups(self):
        for name, group in TABLES["cost_groups"].items():
            for key in ("he", "en", "prompt_he", "prompt_en"):
                self.assertTrue(group[key].strip(), (name, key))
            self.assertTrue(set(group["tracks"]) <= {"software", "hardware"} and group["tracks"], name)
            self.assertIsInstance(group["gross_margin"], bool, name)
            self.assertRegex(group["origin"], r"^(guide:\d+|decision:\d{4}-\d{2}-\d{2}|engine)$", name)
        deferred = [name for name, group in TABLES["cost_groups"].items() if group.get("deferred")]
        self.assertEqual(deferred, ["end_of_life"])

    def test_the_hardware_components_that_were_decided_are_all_there(self):
        hardware = {name for name, group in TABLES["cost_groups"].items() if "hardware" in group["tracks"]}
        decided = {"bom", "installation", "maintenance", "nre", "manufacturing", "logistics", "inventory",
                   "warranty", "unit_recurring", "demo_units", "end_of_life"}
        self.assertTrue(decided <= hardware)
        self.assertEqual(TABLES["cost_groups"]["acquisition"]["he"], "רכישת לקוח")

    def test_value_kinds_and_sources(self):
        counted = {name for name, kind in TABLES["value_kinds"].items() if kind["counted"]}
        self.assertEqual(counted, {"direct_saving", "revenue_impact", "risk_reduction"})
        proven = {name for name, source in TABLES["source_types"].items() if source["proven"]}
        self.assertEqual(proven, {"measured", "customer_number"})
        binding = {name for name, kind in TABLES["evidence_types"].items() if kind["binding"]}
        self.assertEqual(binding, {"paid_pilot", "signed_offer"})

    def test_question_lists(self):
        self.assertEqual([item["id"] for item in TABLES["diagnosis"]], ["icp", "fit", "scope"])
        self.assertEqual((len(TABLES["discovery"]), len(TABLES["postmortem"]), len(TABLES["investor_questions"])),
                         (6, 5, 5))
        commands = set(calc.__dict__) | {"corridor", "evidence", "cost", "discounts", "roi", "wtp", "value"}
        for item in TABLES["investor_questions"]:
            self.assertIn(item["answered_by"], commands, item["id"])

    def test_no_capture_rule_lives_in_the_data(self):
        """The decision: no rule and no numeric range for the share of value to capture."""
        text = read_text(os.path.join(os.path.dirname(SCRIPTS), "data", "tables.json"))
        for word in ("capture_rate", "capture_range", "share_min", "share_max", "recommended_price"):
            self.assertNotIn(word, text)
        source = "".join(read_text(os.path.join(ENGINE, name)) for name in os.listdir(ENGINE) if name.endswith(".py"))
        for word in ("recommend", "suggested_price", "optimal_price", "capture_rate"):
            self.assertNotIn(word, source)

    def test_doctor_agrees_the_data_is_sound(self):
        self.assertEqual(doctor.check_data(TABLES, BANK, STRINGS.table), [])

    def test_doctor_catches_broken_data(self):
        bank = [dict(BANK[0]), dict(BANK[0], level=7, he="", when=[{"op": "like", "path": "x"}], set="pricing.cost.x=1")]
        strings = {"a": {"he": "שלום {x}", "en": "hello {y}"}, "b": {"he": "שלום"}}
        tables = dict(TABLES, business_models={"x": {"track": "air", "unit": "customer", "period": "month"}},
                      metrics=[{"id": "m", "when_he": "כן"}])
        problems = doctor.check_data(tables, bank, strings)
        for expected in ("question P01 appears twice", "question P01 has no he", "question P01 has an unknown level",
                         "question P01 has a broken condition", "question P01 has a set hint outside what can be set",
                         "string a has different placeholders in Hebrew and English", "string b is missing a language",
                         "business model x is not well formed", "metrics has an item that is not in both languages"):
            self.assertIn(expected, problems)

    def test_what_pricing_refers_onward_is_a_finding_it_has_a_text_for(self):
        self.assertEqual([row["code"] for row in TABLES["refers"]],
                         ["negative_corridor", "negative_corridor_below_cost", "corridor_unproven"])
        tables = dict(TABLES, refers=TABLES["refers"] + [{"code": "nowhere"}, {}])
        self.assertEqual(doctor.check_data(tables, BANK, STRINGS.table),
                         ["the refers table names a finding that has no text: nowhere",
                          "the refers table names a finding that has no text: None"])
        self.assertEqual(doctor.check_data({key: value for key, value in TABLES.items() if key != "refers"}, BANK, STRINGS.table), [])


class GuideExampleTest(unittest.TestCase):
    def test_the_guides_own_example(self):
        """Guide, section 3: 500 a month at a 75% target gives a floor of 2,000."""
        data = fixture("saas")
        data["pricing"]["cost"] = {
            "components": [{"id": "c1", "group": "usage", "label": "All in", "amount": 500, "per": "customer",
                            "timing": "monthly", "source": "guide", "as_of": "2026-08-05"}],
            "not_applicable": {group: "example" for group in ("onboarding", "acquisition", "founder_time", "maintenance")},
            "target_margin": {"value": "0.75", "source": "guide"}}
        picture = calc.cost_picture(data, TABLES)
        self.assertEqual((picture["floor"], picture["findings"]), (2000, []))


if __name__ == "__main__":
    unittest.main()
