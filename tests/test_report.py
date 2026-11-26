"""The two documents the engine writes: the founder's report and the customer's value equation."""

import re
import unittest

from helpers import STRINGS, TABLES, fixture, report, state

DASHES = tuple(chr(code) for code in (0x2013, 0x2014, 0x2015))
HEBREW = re.compile("[%s-%s]" % (chr(0x0590), chr(0x05FF)))
INTERNAL = ("Cloud and inference", "Implementation", "Founder selling hours", "60%",
            "floor", "Floor", "רצפה", "עלות מלאה", "margin", "שולי", "below", "מתחת")
INTERNAL_NUMBERS = ("2,000", "800", "400", "200")


def render(data, lang="he"):
    return report.render(data, TABLES, STRINGS, lang)


def tables_in(text):
    """Every Markdown table as a list of rows, each a list of cells."""
    found, current = [], []
    for line in text.split("\n"):
        if line.startswith("|"):
            current.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif current:
            found.append(current)
            current = []
    return found


def with_pilot(data, **pilot):
    base = {"list_price": 3000, "pilot_price": 0, "months": 6, "returns": ["logo"], "discount_documented": True,
            "cash_on_hand": 240000, "monthly_burn": 20000, "exclude": ["c3"]}
    base.update(pilot)
    data["pricing"]["pilot"] = base
    return data


class FounderReportTest(unittest.TestCase):
    def test_the_software_example_in_hebrew(self):
        text = render(fixture("saas"))
        for expected in ("# תמחור במלקחיים: תמונת מצב", "- מיזם: Claimly", "- מטבע: USD",
                         "- בסיס התמחור: ללקוח, לחודש", "- עלות מלאה: 800", "- שולי רווח מטרה: 60%",
                         "- רצפה: 2,000", "- תקרה, כל הערך: 12,000", "- תקרה, ערך מוכח בלבד: 7,500",
                         "מסדרון חיובי: מ-2,000 עד 12,000. הפער: 10,000.", "| 4800 / 24 | 200 |",
                         "| 1,500 | מתחת לרצפה | 10,500 | x8 | 12.5% | 46.7% | כן |",
                         "| 3,000 | בתוך המסדרון | 9,000 | x4 | 25% | 73.3% | לא |",
                         "במחיר 3,000: 86.7%", "- שיחות מתועדות: 2", "- ציפו לשלם: מ-2,000 עד 2,500",
                         "- המחיר הגבוה ביותר שכבר נחתם או שולם: 1,500",
                         "- רכיבי ערך בלי ראיה: Regulatory fine avoided",
                         "מה מושך למעלה במסדרון: בידול, דחיפות, אלוף חזק, הוכחות",
                         "- לא נבדק: נכונות המספרים שמסרתם"):
            self.assertIn(expected, text)
        self.assertNotIn("## שאלות פתוחות", text)

    def test_the_same_report_in_english_has_no_hebrew(self):
        text = render(fixture("saas"), "en")
        self.assertIn("Positive corridor: from 2,000 to 12,000. The gap: 10,000.", text)
        self.assertIn("| 3,000 | inside the corridor | 9,000 | x4 | 25% | 73.3% | no |", text)
        self.assertIn("There is no rule for the share of value captured.", text)
        self.assertFalse(HEBREW.search(text))

    def test_reports_are_clean(self):
        for name in ("saas", "hardware_lease", "negative"):
            for lang in ("he", "en"):
                data = with_pilot(fixture(name))
                text = render(data, lang)
                self.assertEqual(text, render(data, lang), "the same file must give the same report")
                for bad in ("None", "{", "}", "Decimal", "NaN", "E+") + DASHES:
                    self.assertNotIn(bad, text, (name, lang, bad))
                for table in tables_in(text):
                    self.assertEqual({len(row) for row in table}, {len(table[0])}, (name, lang, table[0]))
                self.assertTrue(text.endswith("\n"))
                self.assertNotIn("\n\n\n", text)

    def test_every_hebrew_line_opens_with_hebrew_or_a_number(self):
        for name in ("saas", "negative"):
            data = with_pilot(fixture(name))
            for label in ("components",):
                for component in data["pricing"]["cost"][label]:
                    component["label"] = "רכיב"
            for line in render(data).split("\n"):
                plain = re.sub(r"^[#|\-\s\d.,:%x]+", "", line)
                if plain and plain[0].isalpha() and not line.startswith("|"):
                    self.assertTrue(HEBREW.match(plain[0]), line)

    def test_a_negative_corridor_shows_diagnosis_and_no_price_table(self):
        text = render(fixture("negative"))
        self.assertIn("מסדרון שלילי: התקרה נמוכה מהרצפה.", text)
        self.assertIn("1. האם זה באמת ה-ICP הנכון?", text)
        self.assertIn("3. האם נמכר פיצ'ר", text)
        self.assertNotIn("## המחירים שאתם שוקלים", text)
        self.assertNotIn("אין כלל לחלק שלוקחים מהערך", text)
        data = fixture("negative")
        data["pricing"]["value"]["components"][0]["amount_annual"] = 6000
        self.assertIn("נמוך אפילו מהעלות המלאה", render(data))

    def test_an_empty_file_still_renders(self):
        for lang in ("he", "en"):
            text = render(state.new_state(), lang)
            self.assertIn(STRINGS.t("line.floor_missing", lang), text)
            self.assertIn(STRINGS.t("line.ceiling_missing", lang), text)
            self.assertIn(STRINGS.t("finding.corridor_incomplete", lang), text)
            self.assertIn(STRINGS.t("finding.need_target_margin", lang), text)
            self.assertIn(STRINGS.t("line.computed", lang, items=STRINGS.t("word.none", lang)), text)

    def test_hardware_basis_and_formulas(self):
        text = render(fixture("hardware_lease"))
        self.assertIn("- בסיס התמחור: ליחידה, לחודש", text)
        self.assertIn("| 96000 / 500 / 48 | 4 |", text)
        self.assertIn("| 800 / 4 / 24 | 8.33 |", text)
        self.assertIn("- עלות מלאה: 157.33", text)
        self.assertIn("- רצפה: 314.67", text)

    def test_open_questions_are_listed_once(self):
        data = fixture("saas")
        data["pricing"]["cost"]["components"][0]["source"] = ""
        data["pricing"]["cost"]["challenges"] = ["Is founder time counted twice?", "Is founder time counted twice?"]
        data["pricing"]["evidence_challenges"] = ["What happens after the pilot?"]
        text = render(data, "en")
        section = text.split("## Open questions for you")[1].split("##")[0]
        self.assertEqual(section.count("Where does the number for \"Cloud and inference\" come from?"), 1)
        self.assertEqual(section.count("Is founder time counted twice?"), 1)
        self.assertIn("What happens after the pilot?", section)
        self.assertEqual(len(re.findall(r"^\d+\. ", section, re.M)), 3)

    def test_pilot_review_and_discount_sections(self):
        data = with_pilot(fixture("saas"))
        data["pricing"]["evidence_review"] = [
            {"id": "p2", "holds": "partly", "because": "proven value | is higher\nthan the price", "missing": ""},
            {"id": "p9", "holds": "yes", "because": "stale", "missing": ""}]
        data["pricing"]["discounts"] = [{"customer": "A", "list_price": 3000, "actual_price": 1500,
                                         "reason": "design partner", "get": ["logo"], "until": "2027-05-01"}]
        text = render(data, "en")
        self.assertIn("- A free pilot. Possible mainly with the first design partner", text)
        self.assertIn("- List 3,000, pilot 0, discount 100%", text)
        self.assertIn("- Cash the pilot takes while it runs: 12,000. Revenue from the pilot: 0.", text)
        self.assertIn("- Not counted in the cash: Travel and events", text)
        self.assertIn("- Runway months: 12 before the pilot, 11.4 after it", text)
        self.assertIn("- The runway carries the pilot: yes", text)
        self.assertIn("| 3,000 | partly | proven value / is higher than the price | - |", text)
        self.assertNotIn("stale", text)
        self.assertIn("This is the evidence role's judgement, not a calculation.", text)
        self.assertIn("- List 3,000, actually charged 1,500, average discount 50%", text)

    def test_one_price_conversation_reads_as_one_number(self):
        data = fixture("saas")
        del data["pricing"]["wtp"][1]
        self.assertIn("- ציפו לשלם: 2,500\n", render(data))


class CustomerPageTest(unittest.TestCase):
    def page(self, data, lang="he", price=None):
        return report.equation(data, TABLES, STRINGS, lang, price=price)

    def test_the_page_shows_the_customers_value_and_nothing_internal(self):
        for lang in ("he", "en"):
            text, found = self.page(fixture("saas"), lang, price=3000)
            self.assertEqual(found, [])
            for secret in INTERNAL:
                self.assertNotIn(secret, text, (lang, secret))
            for number in INTERNAL_NUMBERS:
                self.assertIsNone(re.search(r"(?<![\d,.])%s(?![\d,.])" % re.escape(number), text), (lang, number))
            for table in tables_in(text):
                self.assertEqual({len(row) for row in table}, {4})
        text, _ = self.page(fixture("saas"), "en", price=3000)
        for expected in ("# The value equation", "- What happens today without the product: Manual triage by two analysts",
                         "| Direct savings | Analyst hours saved | VP Operations | 90,000 |",
                         "| Risk reduction | Regulatory fine avoided (probability 10% times damage 240,000) | regulator report | 24,000 |",
                         "- Total annual value: 144,000", "- Of which from your own numbers or measured with you: 90,000",
                         "- Further value that is not quantified: Data advantage",
                         "- The proposed price: 3,000 (per customer, per month). Value on the same basis: 12,000, "
                         "4 times the price. You keep: 9,000.",
                         "Every number here has a source."):
            self.assertIn(expected, text)

    def test_without_a_price_the_page_has_no_price_line(self):
        text, found = self.page(fixture("saas"), "en")
        self.assertEqual(found, [])
        self.assertNotIn("proposed price", text)
        text, found = self.page(fixture("negative"), "en")
        self.assertIn("- Total annual value: 18,000", text)

    def test_refused_while_a_number_has_no_source(self):
        data = fixture("saas")
        data["pricing"]["value"]["components"][1]["source"] = " "
        text, found = self.page(data)
        self.assertIsNone(text)
        self.assertEqual([item["code"] for item in found], ["value_no_source"])

    def test_refused_in_a_negative_corridor_and_above_the_value(self):
        text, found = self.page(fixture("negative"), price=1000)
        self.assertEqual((text, [item["code"] for item in found]), (None, ["negative_corridor"]))
        text, found = self.page(fixture("saas"), price=12001)
        self.assertEqual((text, [item["code"] for item in found]), (None, ["equation_price_above_value"]))
        self.assertIsNotNone(self.page(fixture("saas"), price=12000)[0])
        for bad in (0, "abc", -5):
            text, found = self.page(fixture("saas"), price=bad)
            self.assertEqual((text, [item["code"] for item in found]), (None, ["candidate_price_invalid"]))

    def test_refused_while_there_is_no_value_picture(self):
        text, found = self.page(state.new_state())
        self.assertIsNone(text)
        self.assertEqual([item["code"] for item in found], ["need_alternative", "value_empty"])
        data = fixture("hardware_lease")
        del data["pricing"]["basis"]["units_per_customer"]
        self.assertEqual([item["code"] for item in self.page(data)[1]], ["need_units_per_customer_value"])
        data = fixture("saas")
        data["pricing"]["value"]["components"][0]["amount_annual"] = "a lot"
        self.assertEqual([item["code"] for item in self.page(data)[1]], ["value_amount_invalid"])

    def test_hardware_page_is_per_unit(self):
        text, _ = self.page(fixture("hardware_lease"), "en", price=400)
        self.assertIn("(per unit, per month). Value on the same basis: 875, 2.2 times the price. You keep: 475.", text)


class FormattingTest(unittest.TestCase):
    def test_numbers(self):
        from decimal import Decimal as D
        self.assertEqual(report.money(D("1234567.891")), "1,234,567.89")
        self.assertEqual(report.money(D("2000.00")), "2,000")
        self.assertEqual(report.money(None), "?")
        self.assertEqual(report.percent(D("0.4667")), "46.7%")
        self.assertEqual(report.percent(D("1")), "100%")
        self.assertEqual(report.percent(None), "?")
        self.assertEqual(report.multiple(D("2.19")), "x2.2")

    def test_group_names_are_filled_in_the_readers_language(self):
        from pincer_engine._core.text import finding
        found = [finding("cost_group_not_counted", "ask", group="usage"),
                 finding("cost_group_unknown", "stop", id="c1", name="Cloud", group="magic")]
        hebrew = report.localize(found, TABLES, "he")
        english = report.localize(found, TABLES, "en")
        self.assertEqual((hebrew[0]["params"]["name"], english[0]["params"]["name"]), ("שימוש במוצר", "Product usage"))
        self.assertEqual(hebrew[1]["params"]["name"], "Cloud")
        self.assertEqual(found[0]["params"], {"group": "usage"}, "the finding itself is not changed")


if __name__ == "__main__":
    unittest.main()
