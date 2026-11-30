"""advisory-board: the kind of advisor a need leads to, the three mistakes, and the frame of the engagement."""

import unittest
from decimal import Decimal

from helpers import SkillWorkspace, codes

SOUND = ("archetype=mentor", "status=engaged", "contribution=A sounding board for the CEO", "expectations=One call a month, A review of the hiring plan",
         "rhythm=monthly", "hours=6", "equity=0.25", "vesting_years=2", "letter=yes", "last_update=2026-11-01")


class AdvisoryCase(SkillWorkspace):
    SKILL, PACKAGE = "advisory-board", "advisory_engine"

    def need(self, *pairs):
        return self.ok("need", "--write", *pairs)["record"]

    def advisor(self, *pairs, name="Dana"):
        return self.ok("advisor", "--write", "--add", "name=" + name, *pairs)["added"]["id"]

    def change(self, advisor, *pairs):
        return self.ok("advisor", "--write", "--id", advisor, *pairs)["changed"]

    def only(self, *pairs, without=()):
        """A sound advisor with some facts left out or changed. Whoever was there before has left the board."""
        for earlier in self.saved().get("advisory", {}).get("advisors", []):
            self.change(earlier["id"], "status=ended")
        kept = [pair for pair in SOUND if pair.split("=")[0] not in without and pair.split("=")[0] not in [new.split("=")[0] for new in pairs]]
        return self.advisor(*kept, *pairs)

    def view(self, command, lang="en", today=None):
        return self.run_json(command, "--lang", lang, *(["--today", today] if today else []))

    def found(self, command="board", severity=None, today=None):
        return codes(self.view(command, today=today)[1]["findings"], severity)

    def text(self, code, command="board", lang="en", today=None):
        return [entry["text"] for entry in self.view(command, lang, today)[1]["findings"] if entry["code"] == code][0]

    def page(self, *argv, lang="en"):
        return self.run_text("profile", "--lang", lang, *argv)


class TablesTest(AdvisoryCase):
    def test_the_three_engines_and_the_lists(self):
        engines = self.ok("engines", "--lang", "en")["items"]
        self.assertEqual([(row["id"], row["short"]) for row in engines], [("mentor", "CEO Mentor"), ("rainmaker", "Rainmaker"), ("expert", "Domain Expert")])
        self.assertEqual(engines[0]["text"], 'The CEO\'s Strategic Advisor ("CEO Mentor")')
        self.assertEqual(engines[1]["profile"], "A business development or sales executive (SVP/VP) with a proven sales track record and an "
                                                "extensive network in your target market.")
        self.assertTrue(engines[2]["validate"].startswith("Do not be blinded by polished conference speeches"))
        self.assertNotIn("validate", engines[0])
        self.assertEqual([len(self.ok(command)["items"]) for command in ("structure", "mistakes", "tools")], [3, 3, 4])
        self.assertEqual(self.ok("mistakes", "--lang", "en")["items"][2]["text"], "Too Big, Too Soon: Start with 2 to 3 truly impactful advisors.")
        self.assertEqual([row["by"] for row in self.ok("tools", "--lang", "en")["items"]],
                         ["The skill drafts it", "The venture's lawyer", "The venture's lawyer", "The skill drafts it"])
        self.assertIn("בורד היועצים", self.ok("tools")["items"][1]["text"])
        self.assertTrue(self.refused("recruit").startswith("usage: advisory"))


class MatchTest(AdvisoryCase):
    def test_without_a_core_need_there_is_nothing_to_match(self):
        code, payload = self.view("match")
        self.assertEqual((code, payload["need"], payload["archetype"], payload["funnel_ends"]), (1, None, None, []))
        self.assertEqual(codes(payload["findings"]), ["no_core_need"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "Which of the three value engines is most critical right now: the management challenge, the business "
                                 "breakthrough or building trust? The answer focuses the search."))
        self.need("stuck=We cannot get a first meeting")
        self.assertEqual(self.found("match"), ["no_core_need"])

    def test_each_need_leads_to_its_kind_of_advisor(self):
        for core, need, archetype in (("management", "The management challenge", "mentor"), ("trust", "Building trust", "expert")):
            self.need("core=" + core)
            code, payload = self.view("match")
            self.assertEqual((code, payload["need"], payload["archetype"]["id"], payload["funnel_ends"]), (0, need, archetype, []))
            self.assertEqual(codes(payload["findings"]), ["need_maps"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("note", 'The need "Building trust" leads to the archetype: Trust & Credibility Spillover (The Domain '
                                  "Expert/Validator). A globally recognized domain expert who is highly appreciated within your industry."))
        self.assertEqual(payload["archetype"]["short"], "Domain Expert")
        hebrew = self.view("match", "he")[1]
        self.assertEqual((hebrew["need"], hebrew["archetype"]["profile"]), ("בניית אמון", "מומחה תחום מוכר בעולם, שמוערך מאוד בתעשייה שלכם."))
        self.assertTrue(hebrew["findings"][0]["text"].startswith('הצורך "בניית אמון" מוביל לארכיטיפ: אמון ואמינות שעוברים אליכם'))
        self.refused("need", "core=fame")

    def test_a_rainmaker_is_matched_to_one_end_of_the_funnel(self):
        self.need("core=breakthrough")
        code, payload = self.view("match")
        self.assertEqual((code, payload["archetype"]["id"]), (1, "rainmaker"))
        self.assertEqual([row["id"] for row in payload["funnel_ends"]], ["top", "bottom"])
        self.assertEqual(codes(payload["findings"]), ["need_maps", "funnel_end_open"])
        self.assertEqual((payload["findings"][1]["severity"], payload["findings"][1]["text"]),
                         ("ask", "At which part of the sales process is the help needed: the top of the funnel or the bottom?"))
        self.need("funnel_end=top")
        self.assertEqual(self.found("match"), ["need_maps"])
        self.need("core=trust")
        self.assertEqual(self.view("match")[1]["funnel_ends"], [])


class BoardTest(AdvisoryCase):
    def test_an_empty_board(self):
        code, payload = self.view("board")
        self.assertEqual((code, payload["advisors"], payload["engaged"], payload["findings"]), (0, [], 0, []))
        self.assertEqual(payload["reference"], {"hours_low": 4, "hours_high": 8, "equity_low": Decimal("0.1"), "equity_high": Decimal("0.5"),
                                                "vesting_low": 2, "vesting_high": 3, "board": 3, "validations": 12, "quarter_days": 92})

    def test_a_sound_advisor_asks_nothing(self):
        advisor = self.advisor(*SOUND)
        code, payload = self.view("board")
        self.assertEqual((code, payload["findings"], payload["engaged"]), (0, [], 1))
        self.assertEqual(payload["advisors"], [{"id": advisor, "name": "Dana", "status": "On the board", "archetype": "CEO Mentor",
                                                "hours": 6, "equity": Decimal("0.25")}])

    def test_the_core_need_has_someone_on_the_list(self):
        self.need("core=trust")
        entry = self.view("board")[1]["findings"][0]
        self.assertEqual((entry["code"], entry["severity"], entry["text"]),
                         ("need_uncovered", "ask", "No advisor on the list answers the core need: Trust & Credibility Spillover "
                                                   "(The Domain Expert/Validator). Who are you looking for?"))
        mentor = self.advisor(*SOUND)
        self.assertEqual(self.found(), ["need_uncovered"])
        expert = self.advisor("archetype=expert", "contribution=Credibility with insurers", "expectations=Two reference calls a quarter",
                              "validated=12", name="Lee")
        self.assertEqual(self.found(), [])
        self.change(expert, "status=ended")
        self.assertEqual(self.found(), ["need_uncovered"])
        self.change(expert, "status=approached", "rhythm=quarterly")
        self.assertEqual(self.found(), [])
        self.assertEqual(self.view("board")[1]["advisors"][1], {"id": expert, "name": "Lee", "status": "Approached", "archetype": "Domain Expert",
                                                                "hours": None, "equity": None})
        self.assertEqual(mentor, "V1")

    def test_too_big_too_soon(self):
        for name in ("Ann", "Bob", "Cal"):
            self.advisor(*SOUND, name=name)
        self.advisor(*SOUND, "status=candidate", name="Dov")
        code, payload = self.view("board")
        self.assertEqual((code, payload["engaged"], payload["findings"]), (0, 3, []))
        self.advisor(*SOUND, name="Eve")
        code, payload = self.view("board")
        self.assertEqual((code, payload["engaged"], codes(payload["findings"])), (1, 4, ["board_too_big"]))
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("ask", "There are 4 advisors on the board. By the guide you start with 2 to 3 who truly make a difference. "
                                 "Which of them really moves something?"))

    def test_a_new_name_is_a_candidate_and_is_asked_about(self):
        advisor = self.advisor()
        code, payload = self.view("board")
        self.assertEqual((code, codes(payload["findings"])), (1, ["no_archetype", "no_contribution", "no_expectations"]))
        self.assertEqual({entry["severity"] for entry in payload["findings"]}, {"ask"})
        self.assertEqual(payload["advisors"][0], {"id": advisor, "name": "Dana", "status": "A candidate", "archetype": None, "hours": None, "equity": None})
        self.assertTrue(payload["findings"][0]["text"].startswith("The kind of advisor Dana is was not recorded"))
        self.assertEqual(payload["findings"][1]["text"], "What will Dana contribute in practice? An advisor chosen for the logo on the "
                                                         "website is the guide's first mistake.")
        self.assertTrue(payload["findings"][2]["text"].startswith("The expectations of Dana are not defined."))
        self.assertIn("name is required", self.refused("advisor", "--add", "archetype=mentor"))
        for pair in ("archetype=guru", "status=maybe", "rhythm=daily", "hours=many", "letter=perhaps", "last_update=soon"):
            self.refused("advisor", "--id", advisor, pair)

    def test_an_advisor_who_left_is_not_asked_about(self):
        advisor = self.advisor("status=ended")
        code, payload = self.view("board")
        self.assertEqual((code, payload["findings"], payload["advisors"][0]["status"]), (0, [], "Ended"))
        self.change(advisor, "status=candidate")
        self.assertEqual(len(self.found()), 3)

    def test_each_gap_is_asked_about_on_its_own(self):
        for without, pairs, expected in ((("contribution",), (), ["no_contribution"]), (("expectations",), (), ["no_expectations"]),
                                         (("rhythm",), (), ["no_rhythm"]), ((), ("letter=no",), ["no_letter"]),
                                         (("letter",), (), ["no_letter"]), (("vesting_years",), (), ["no_vesting"]),
                                         ((), ("commission=yes",), ["commission_and_equity"]), ((), ("commission=no",), []),
                                         (("rhythm", "letter", "last_update"), ("status=approached",), ["no_rhythm"]),
                                         (("rhythm", "letter", "last_update"), ("status=candidate",), []),
                                         (("vesting_years", "equity"), ("commission=yes",), []),
                                         (("vesting_years",), ("commission=yes", "equity=0"), [])):
            self.only(*pairs, without=without)
            self.assertEqual(self.found(), expected, (without, pairs))

    def test_the_texts_of_the_terms(self):
        self.only("letter=no", "commission=yes", without=("rhythm", "vesting_years"))
        asked = {entry["code"]: entry["text"] for entry in self.view("board")[1]["findings"]}
        self.assertEqual(sorted(asked), ["commission_and_equity", "no_letter", "no_rhythm", "no_vesting"])
        self.assertEqual(asked["no_rhythm"], "No rhythm is set with Dana: a monthly call or a quarterly meeting?")
        self.assertEqual(asked["no_vesting"], "Equity is recorded for Dana with no vesting period. The guide speaks of 2 to 3 years. "
                                              "Over how many years does it vest?")
        self.assertTrue(asked["commission_and_equity"].startswith("Dana gets both equity and a commission."))
        self.assertTrue(asked["no_letter"].startswith("Dana is on the board with no signed engagement letter."))
        self.assertIn("נרשם אקוויטי ל-Dana בלי תקופת הבשלה. המדריך מדבר על 2 עד 3 שנים.", self.text("no_vesting", lang="he"))

    def test_an_experts_reputation_is_validated_with_a_dozen_executives(self):
        advisor = self.advisor(*SOUND)
        self.change(advisor, "archetype=expert")
        self.assertEqual(self.text("expert_not_validated"),
                         "The reputation of Dana was validated with 0 executives in the field. The guide asks for at least 12, "
                         "locally and globally. Whom else do you check with?")
        self.change(advisor, "validated=11")
        self.assertIn("was validated with 11 executives", self.text("expert_not_validated"))
        self.change(advisor, "validated=12")
        self.assertEqual(self.found(), [])
        self.change(advisor, "validated=0", "archetype=rainmaker")
        self.assertEqual(self.found(), [])

    def test_hours_and_equity_are_held_against_the_guides_reference_point(self):
        advisor = self.advisor(*SOUND)
        for pair, expected in (("hours=3.9", ["hours_below_reference"]), ("hours=4", []), ("hours=8", []), ("hours=8.5", ["hours_above_reference"]),
                               ("hours=6", []), ("equity=0.09", ["equity_below_reference"]), ("equity=0.1", []), ("equity=0.5", []),
                               ("equity=0.51", ["equity_above_reference"])):
            self.change(advisor, pair)
            code, payload = self.view("board")
            self.assertEqual((code, codes(payload["findings"])), (0, expected), pair)
            self.assertEqual({entry["severity"] for entry in payload["findings"]} - {"note"}, set(), pair)
        self.assertEqual(self.text("equity_above_reference"),
                         "The equity of Dana is 0.51%, above the guide's reference point for the pre-seed stage: 0.1% to 0.5%. "
                         "The compensation should reflect the expected involvement and value.")
        self.change(advisor, "equity=0.05", "hours=2")
        asked = {entry["code"]: entry["text"] for entry in self.view("board")[1]["findings"]}
        self.assertEqual(asked["hours_below_reference"], "The commitment of Dana is 2 hours a month, below the guide's reference point "
                                                         "for the early stages: 4 to 8.")
        self.assertTrue(asked["equity_below_reference"].startswith("The equity of Dana is 0.05%, below the guide's reference point"))
        self.change(advisor, "hours=20")
        self.assertEqual(self.text("hours_above_reference"), "The commitment of Dana is 20 hours a month, above the guide's reference "
                                                             "point for the early stages: 4 to 8.")

    def test_an_advisor_on_the_board_gets_a_quarterly_update(self):
        self.only(without=("last_update",))
        self.assertEqual(self.found(), ["no_update_yet"])
        self.assertTrue(self.text("no_update_yet").startswith("Dana has not received a quarterly update yet."))
        advisor = self.only("last_update=2026-08-31")
        self.assertEqual(self.found(), [], "ninety two days is a quarter")
        self.assertEqual(self.text("update_due", today="2026-12-02"),
                         "The last update to Dana went out 93 days ago, more than a quarter. When does the next one go out?")
        self.change(advisor, "status=approached")
        self.assertEqual(self.found(today="2026-12-02"), [])


class ProfileTest(AdvisoryCase):
    def test_the_frame_before_a_need_is_named(self):
        code, out, _ = self.page()
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("# The advisor sought\n\nThe core need right now: Not set\n\n"
                                       "## Engagement, commitment and compensation\n\n"
                                       "- Engagement: A monthly call or a quarterly meeting. Set clear expectations"))
        self.assertIn("\n- Commitment: 4 to 8 hours per month is a standard and reasonable expectation at early stages.\n"
                      "- Compensation: The standard for the Pre-Seed stage is 0.1% - 0.5% in equity (vesting over 2-3 years).", out)
        self.assertTrue(out.endswith("\nThe numbers are the guide's reference point, not a rule. The compensation is set between the venture "
                                     "and the advisor, and the advisor agreement is written by the venture's lawyer.\n\n"
                                     "## The three mistakes to avoid\n\n"
                                     "- Big Names, Little Contribution: Choosing advisors just for the logo on your website.\n"
                                     "- Lack of Clarity: Not clearly defining expectations and areas of responsibility.\n"
                                     "- Too Big, Too Soon: Start with 2 to 3 truly impactful advisors.\n"))
        self.assertNotIn("## The archetype", out)

    def test_the_advisor_the_need_leads_to(self):
        self.need("core=management")
        code, out, _ = self.page()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(
            '# The advisor sought\n\nThe core need right now: The management challenge\n\n'
            '## The archetype: The CEO\'s Strategic Advisor ("CEO Mentor")\n\n'
            "A former founding CEO from a scaled startup or a highly experienced executive.\n\n## What this advisor gives\n\n"
            "- The need: Help with team building, defining company culture and values,"))
        self.assertIn("\n- The value: Improving CEO to being a better leader", out)
        self.assertNotIn("Do not be blinded", out)
        self.need("core=trust")
        out = self.page()[1]
        self.assertIn("\nA globally recognized domain expert who is highly appreciated within your industry.\n\n"
                      "Do not be blinded by polished conference speeches or social media activity: validate their reputation", out)
        hebrew = self.page(lang="he")[1]
        self.assertTrue(hebrew.startswith("# פרופיל היועץ המבוקש\n\nהצורך המרכזי כרגע: בניית אמון\n\n"
                                          "## הארכיטיפ: אמון ואמינות שעוברים אליכם (Domain Expert / Validator)\n\n"))
        self.assertIn("\n## מעורבות, מחויבות ותגמול\n\n- מעורבות: שיחה חודשית או פגישה רבעונית.", hebrew)
        self.assertIn("\n## שלוש הטעויות שנמנעים מהן\n\n- שמות גדולים, תרומה קטנה: בוחרים יועצים רק בשביל הלוגו באתר.\n", hebrew)

    def test_what_was_agreed_with_one_advisor(self):
        self.need("core=trust")
        advisor = self.advisor(*SOUND)
        code, out, _ = self.page("--advisor", advisor)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith('# The engagement frame: Dana\n\nThe core need right now: Building trust\n\n'
                                       '## The archetype: The CEO\'s Strategic Advisor ("CEO Mentor")\n\n'))
        self.assertIn("\n## What was agreed with Dana\n\n- Contribution: A sounding board for the CEO\n"
                      "- Expectations: One call a month, A review of the hiring plan\n- Rhythm: A monthly call\n- Hours a month: 6\n"
                      "- Equity, in percent: 0.25\n- Vesting, in years: 2\n\n## The three mistakes to avoid\n", out)
        other = self.advisor("equity=0", name="Lee")
        code, out, _ = self.page("--advisor", other)
        self.assertEqual(code, 1)
        self.assertNotIn("## The archetype", out)
        self.assertIn("\n## What was agreed with Lee\n\n- Contribution: Not set\n- Expectations: Not set\n- Rhythm: Not set\n"
                      "- Hours a month: Not set\n- Equity, in percent: 0\n- Vesting, in years: Not set\n", out)
        target = self.folder + "/advisor.md"
        code, payload = self.run_json("profile", "--advisor", other, "--out", target)
        self.assertEqual(codes(payload["findings"]), ["no_archetype", "no_contribution", "no_expectations"])
        with open(target, encoding="utf-8") as handle:
            self.assertTrue(handle.read().startswith("# מסגרת המעורבות: Lee\n\nהצורך המרכזי כרגע: בניית אמון\n"))
        self.assertIn("no record with the id", self.refused("profile", "--advisor", "V9"))

    def test_the_page_of_an_advisor_asks_about_the_advisor_and_the_page_of_the_need_about_the_need(self):
        advisor = self.advisor(*SOUND)
        self.assertEqual(self.page("--advisor", advisor)[0], 0, "the missing need is asked about on the page of the need")
        code, payload = self.run_json("profile", "--out", self.folder + "/sought.md", "--lang", "en")
        self.assertEqual((code, codes(payload["findings"])), (1, ["no_core_need"]))


if __name__ == "__main__":
    unittest.main()
