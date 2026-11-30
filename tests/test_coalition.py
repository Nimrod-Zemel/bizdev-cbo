"""coalition-selling: the map of seven figures, the colour of a deal, the objections and the plan to signature."""

import copy
import unittest

from helpers import SHARED, SkillWorkspace, codes, state

FIGURES = ["champion", "buyer", "user", "gatekeeper", "procurement", "finance", "blocker"]
TESTED = ("champion_pain=yes", "champion_access=yes", "champion_gain=yes", "champion_delivers=yes")


class CoalitionCase(SkillWorkspace):
    SKILL, PACKAGE = "coalition-selling", "coalition_engine"
    TODAY = "2026-10-20"

    def setUp(self):
        super().setUp()
        self.lead = self.add_lead("Northwind", today="2026-10-01")

    def seat(self, figure, *pairs):
        return self.ok("seat", "--lead", self.lead, "--figure", figure, "--write", *pairs)["seat"]

    def facts(self, *pairs):
        return self.ok("facts", "--lead", self.lead, "--write", *pairs)["record"]

    def step(self, *pairs):
        return self.ok("step", "--lead", self.lead, "--write", "--add", *pairs)["added"]

    def objection(self, *pairs, said=None):
        argv = ["objection", "--lead", self.lead, "--write", "--add"] + list(pairs) + (["--stdin"] if said else [])
        return self.ok(*argv, stdin=said)["added"]

    def check(self, lang="en", today=None, write=False):
        argv = ["check", "--lead", self.lead, "--lang", lang] + (["--today", today] if today else []) + (["--write"] if write else [])
        return self.run_json(*argv)

    def found(self, severity=None, **options):
        return codes(self.check(**options)[1]["findings"], severity)

    def text(self, code, lang="en"):
        return [entry["text"] for entry in self.check(lang)[1]["findings"] if entry["code"] == code][0]

    def held(self):
        return {row["id"] for row in self.check()[1]["conditions"] if row["holds"]}

    def stage(self, stage):
        data = self.saved()
        data["leads"][0]["stage"] = stage
        state.save(self.state, data)

    def sample(self):
        """The sample map of the guide's appendix A."""
        self.seat("champion", "name=Michael, Director of Claims Ops", "stance=5", "paid=reputation", "via=Intro from Sarah",
                  "cares=15 weekly hours of manual triage", "next=Forwards the one-pager to the VP", "due=2026-10-24")
        self.seat("buyer", "name=Linda, VP Operations", "stance=3", "via=Michael", "next=Alignment meeting", "due=2026-10-30",
                  "heard=A 20-minute meeting, a question about price")
        self.seat("user", "name=3 claim handlers", "stance=2", "next=Walkthrough before the pilot", "due=2026-10-28")
        self.seat("gatekeeper", "name=Dana, Security Lead", "stance=3", "via=Michael", "next=Questionnaire returned", "due=2026-10-22")
        self.seat("procurement", "next=Michael checks who handles new vendors")
        self.seat("finance", "name=Through Linda", "stance=1", "next=A question to Linda at the alignment meeting")
        self.seat("blocker", "name=Tom, built the manual process", "stance=2", "next=Ask Michael what Tom gains from success")
        self.facts("meetings=3")

    def green(self):
        """A deal in which every green condition holds and nothing is asked."""
        for figure in ("champion", "buyer"):
            self.seat(figure, "name=%s person" % figure, "stance=5", "paid=time")
        for figure, via in (("user", "Ann"), ("gatekeeper", "Bob"), ("procurement", "Cal")):
            self.seat(figure, "name=%s person" % figure, "stance=3", "next=Call", "due=2026-11-15", "via=" + via)
        self.seat("finance", "vacant=yes")
        self.seat("blocker", "name=Tom", "stance=3", "next=Call", "due=2026-11-15")
        self.facts("meetings=4", "open_veto=no", "blocker_neutralized=yes", "plan_approved=yes", "paper_mapped=yes",
                   "story_written=yes", "budget_line=Claims tooling", "budget_owner=Linda", "budget_year=2027", *TESTED)
        self.step("what=Agree on the measure", "theirs=Michael", "due=2026-10-10", "done_on=2026-10-09",
                  "figures=champion,buyer,user,gatekeeper")
        self.step("what=Security review", "theirs=Dana", "due=2026-11-20", "figures=procurement,blocker")


class TablesTest(CoalitionCase):
    def test_the_seven_figures_in_the_guides_order(self):
        figures = self.ok("figures", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in figures], FIGURES)
        self.assertEqual((figures[0]["text"], figures[0]["who"], figures[0]["holds"], figures[0]["asks"]),
                         ("The Champion", "A mid-level manager or team lead who lives the pain",
                          "Energy, access, the internal story", '"Will this advance me or expose me?"'))
        self.assertEqual(self.ok("figures")["items"][6]["text"], "החוסם (The Blocker)")
        self.assertEqual({row["id"]: row.get("answer") for row in figures},
                         {"champion": None, "buyer": "number", "user": "demo", "gatekeeper": "written",
                          "procurement": "written", "finance": None, "blocker": None})

    def test_the_scale_the_light_and_the_lists(self):
        self.assertEqual([(row["id"], row["text"]) for row in self.ok("stances", "--lang", "en")["items"]],
                         [("1", "Unaware of us"), ("2", "Heard, not met"), ("3", "Met, neutral"), ("4", "Supportive"), ("5", "Committed")])
        light = self.tables["light"]
        self.assertEqual([sum(1 for row in light if row["color"] == color) for color in ("green", "yellow", "red")], [5, 5, 5])
        self.assertEqual([row["he"] for row in self.tables["lights"]],
                         ["ירוק, עסקה חיה", "צהוב, לא לספור, להכריע תוך 14 יום", "אדום, לסגור בכבוד ולזוז"])
        sizes = {"sizes": 2, "protocol": 4, "handling": 5, "indecision": 4, "template": 8, "alignment": 4, "limits": 3,
                 "mistakes": 9, "cheatsheet": 12, "postmortem": 6}
        for command, size in sizes.items():
            self.assertEqual(len(self.ok(command)["items"]), size, command)
        self.assertEqual(self.ok("limits", "--lang", "en")["items"][1]["text"], "What the pilot does not prove")
        self.assertEqual([sum(1 for row in self.tables["bank"] if row["figure"] == figure) for figure in FIGURES], [3, 4, 3, 4, 4, 3, 3])

    def test_one_figure_in_full(self):
        buyer = self.ok("figure", "--id", "buyer", "--lang", "en")
        self.assertEqual((buyer["figure"]["text"], buyer["figure"]["answer"]), ("The Economic Buyer", "A number"))
        self.assertEqual(len(buyer["discovery"]), 4)
        self.assertEqual(buyer["discovery"][3], '"What\'s the one number you\'d want to see move?"')
        self.assertEqual((len(buyer["objections"]), buyer["notes"]), (4, []))
        self.assertEqual(buyer["objections"][0]["says"], '"We don\'t have budget for this quarter."')
        self.assertTrue(buyer["objections"][0]["means"].startswith("Priority, not money."))
        self.assertTrue(all(row["figure"] == "buyer" for row in buyer["objections"]))
        champion = self.ok("figure", "--id", "champion")
        self.assertNotIn("answer", champion["figure"])
        self.assertEqual(len(champion["notes"]), 2)
        self.assertTrue(champion["notes"][0].startswith("מבחן האלוף: אלוף אמיתי עומד בשלושה"))
        self.assertEqual(self.ok("figure", "--id", "finance", "--lang", "en")["figure"]["through"], "via the champion or the buyer")
        self.assertEqual(self.ok("figure", "--id", "blocker")["figure"]["through"], "לאלוף, לא לחוסם")
        self.assertIn("unknown id", self.refused("figure", "--id", "cfo"))

    def test_usage(self):
        for command in (["check"], ["map"], ["plan"], ["kit"], ["seat"], ["figure"], ["facts"], ["step"], ["objection"]):
            self.assertTrue(self.refused(*command).startswith("usage: coalition"), command)

    def test_the_conditions_are_checked_like_a_rule_table(self):
        problems = self.engine.data_problems
        self.assertEqual(problems(self.tables, SHARED, {}), [])
        broken = copy.deepcopy(self.tables)
        broken["light"][0]["when"][0]["op"] = "about"
        broken["mapped"][1]["when"] = [{"path": "champion", "op": "eq"}]
        broken["light"][14]["color"] = "blue"
        self.assertEqual(problems(broken, SHARED, {}),
                         ["row green1 in light has a broken condition", "row committed in mapped compares with nothing",
                          "light row red5 has an unknown colour"])


class SeatTest(CoalitionCase):
    def test_a_new_map_has_seven_empty_rows(self):
        seats = self.ok("seat", "--lead", self.lead, "--lang", "en")["seats"]
        self.assertEqual([row["figure"] for row in seats], FIGURES)
        self.assertEqual(seats[1], {"figure": "buyer", "figure_name": "The Economic Buyer", "vacant": False, "empty": True, "level": 0})
        self.assertNotIn("coalition", self.saved())

    def test_a_row_is_filled_and_kept(self):
        seat = self.seat("buyer", "name=Linda, VP Operations", "stance=3", "cares=Cycle time", "via=Michael", "touch=2026-10-14")
        self.assertEqual(seat, {"name": "Linda, VP Operations", "stance": 3, "cares": "Cycle time", "via": "Michael",
                                "touch": "2026-10-14", "figure": "buyer", "figure_name": "הקונה הכלכלי (Economic Buyer)",
                                "vacant": False, "empty": False, "level": 3})
        self.assertEqual(self.seat("buyer", "next=Alignment meeting", "due=2026-10-30")["name"], "Linda, VP Operations")
        kept = self.saved()["coalition"]["maps"][self.lead]["buyer"]
        self.assertEqual((kept["stance"], kept["next"], kept["updated"]), (3, "Alignment meeting", self.TODAY))
        self.assertEqual(self.ok("seat", "--lead", self.lead, "--figure", "buyer")["seat"]["due"], "2026-10-30")
        self.assertEqual(self.ok("seat", "--lead", self.lead)["seats"][1]["level"], 3)

    def test_looking_at_a_row_files_nothing(self):
        self.ok("seat", "--lead", self.lead, "--figure", "buyer", "--write")
        self.assertNotIn("coalition", self.saved())

    def test_a_row_is_vacant_or_it_has_a_name_and_a_stance(self):
        self.assertIn("needs a stance", self.refused("seat", "--lead", self.lead, "--figure", "buyer", "name=Linda"))
        self.assertEqual(self.seat("finance", "vacant=yes"),
                         {"vacant": True, "figure": "finance", "figure_name": "הכספים (Finance / FP&A)", "empty": False, "level": 0})
        self.assertIn("vacant or it has a name", self.refused("seat", "--lead", self.lead, "--figure", "finance", "name=Rita", "stance=2"))
        self.assertEqual(self.seat("finance", "vacant=no", "name=Rita", "stance=2")["level"], 2)
        self.assertIn("vacant or it has a name", self.refused("seat", "--lead", self.lead, "--figure", "finance", "vacant=yes"))

    def test_what_a_row_may_hold_is_checked(self):
        for pairs in (["stance=6"], ["stance=0"], ["paid=smiles"], ["due=soon"], ["mood=good"], ["vacant=maybe"]):
            self.refused("seat", "--lead", self.lead, "--figure", "buyer", *pairs)
        self.assertIn("unknown id", self.refused("seat", "--lead", self.lead, "--figure", "cfo", "name=X", "stance=1"))
        self.assertIn("--figure", self.refused("seat", "--lead", self.lead, "name=X", "stance=1"))
        self.refused("seat", "--lead", "L9", "--figure", "buyer", "name=X", "stance=1")

    def test_level_five_means_paid_in_currency(self):
        seat = self.seat("champion", "name=Michael", "stance=5", "next=Call", "due=2026-11-01")
        self.assertEqual((seat["stance"], seat["level"]), (5, 4))
        self.facts(*TESTED)
        code, payload = self.check()
        self.assertEqual(code, 1)
        asked = [entry for entry in payload["findings"] if entry["code"] == "committed_without_currency"][0]
        self.assertEqual((asked["severity"], asked["text"]),
                         ("ask", "Level 5 means paid in currency. What did Michael (The Champion) pay with? "
                                 "Until it is recorded, the row counts as level 4."))
        self.assertIn("At level 4 on the map of Northwind: The Champion.", self.text("rows_supporting"))
        self.assertNotIn("green1", self.held())
        self.assertEqual(self.seat("champion", "paid=time,reputation")["level"], 5)
        self.assertNotIn("committed_without_currency", self.found())
        self.assertNotIn("rows_supporting", self.found())
        self.seat("buyer", "name=Linda", "stance=4")
        self.assertNotIn("committed_without_currency", self.found())


class MapTest(CoalitionCase):
    def test_empty_rows_are_named_and_a_vacant_row_is_not_empty(self):
        self.seat("champion", "name=Michael", "stance=3")
        self.seat("finance", "vacant=yes")
        code, payload = self.check()
        self.assertEqual((code, codes(payload["findings"], "ask")), (1, ["deal_yellow", "rows_empty", "seats_without_next", "champion_untested"]))
        self.assertEqual(self.text("rows_empty"),
                         "Empty rows on the map of Northwind: The Economic Buyer, The End User, The Technical Gatekeeper "
                         "(IT / Security / Data), Procurement & Legal, The Blocker. An empty row is a red flag: who holds this hat, "
                         "and what question will fill it?")
        self.assertIn("שורות ריקות במפה של Northwind: הקונה הכלכלי (Economic Buyer), ", self.text("rows_empty", "he"))
        self.assertEqual(payload["mapped"], ["all seven rows filled", "champion and economic buyer at level 5",
                                             "technical gatekeeper and procurement at least level 3", "the blocker identified by name"])

    def test_the_buyer_row_is_the_only_question_after_two_meetings(self):
        self.seat("champion", "name=Michael", "stance=3")
        self.assertNotIn("buyer_unknown", self.found())
        self.facts("meetings=1")
        self.assertNotIn("buyer_unknown", self.found())
        self.facts("meetings=2")
        self.assertEqual(self.text("buyer_unknown"), "There is no name in the economic buyer row of Northwind after 2 meetings. "
                                                     "That is the only question for the next meeting: who signs?")
        self.seat("buyer", "name=Linda", "stance=1")
        self.assertNotIn("buyer_unknown", self.found())

    def test_meetings_are_the_conversations_on_file_unless_the_founder_states_a_number(self):
        self.assertEqual(self.check()[1]["meetings"], 0)
        for day in ("2026-10-05", "2026-10-12"):
            self.ok("talk", "--write", "--add", "lead=" + self.lead, "date=" + day, "with=Michael")
        self.assertEqual(self.check()[1]["meetings"], 2)
        self.assertIn("buyer_unknown", self.found())
        self.facts("meetings=5")
        self.assertEqual(self.check()[1]["meetings"], 5)
        self.facts("meetings=0")
        self.assertEqual(self.check()[1]["meetings"], 0)

    def test_levels_one_and_four_are_noted(self):
        self.seat("champion", "name=Michael", "stance=4")
        self.seat("finance", "name=Rita", "stance=1")
        self.seat("user", "name=Handlers", "stance=2")
        payload = self.check()[1]
        notes = {entry["code"]: entry for entry in payload["findings"] if entry["severity"] == "note"}
        self.assertEqual(notes["rows_unaware"]["text"],
                         "Figures at level 1 on the map of Northwind, who have not heard of you yet: Finance / FP&A.")
        self.assertEqual(notes["rows_supporting"]["text"],
                         "At level 4 on the map of Northwind: The Champion. Level 4 is not progress: a supporter who paid nothing. "
                         "Only level 5 counts.")
        self.seat("champion", "stance=3")
        self.seat("finance", "stance=2")
        self.assertEqual(set(self.found("note")) & {"rows_unaware", "rows_supporting"}, set())

    def test_every_named_row_below_five_has_a_next_step(self):
        self.seat("champion", "name=Michael", "stance=5", "paid=time")
        self.seat("buyer", "name=Linda", "stance=4")
        self.seat("user", "name=Handlers", "stance=2", "next=Walkthrough")
        self.seat("finance", "vacant=yes")
        self.assertEqual(self.text("seats_without_next"),
                         "There is no next step with: The Economic Buyer (Northwind). What is the step with each, and by when?")
        self.seat("buyer", "next=Alignment meeting")
        self.assertNotIn("seats_without_next", self.found())

    def test_a_step_on_the_map_that_passed_is_asked_about(self):
        self.seat("buyer", "name=Linda", "stance=3", "next=Alignment meeting", "due=2026-10-19")
        self.seat("procurement", "next=Michael checks who handles new vendors", "due=2026-10-19")
        self.seat("finance", "vacant=yes", "next=Nothing", "due=2026-10-01")
        self.assertEqual(self.text("seat_step_overdue"),
                         "The step with Linda (The Economic Buyer) was due by 2026-10-19: Alignment meeting. What happened to it?")
        self.assertEqual(self.text("fill_step_overdue"),
                         "The step meant to fill the row of Procurement & Legal was due by 2026-10-19: Michael checks who handles "
                         "new vendors. What happened to it?")
        found = self.found()
        self.assertEqual((found.count("seat_step_overdue"), found.count("fill_step_overdue")), (1, 1))
        self.seat("buyer", "due=" + self.TODAY)
        self.seat("procurement", "due=" + self.TODAY)
        self.assertEqual(set(self.found()) & {"seat_step_overdue", "fill_step_overdue"}, set())
        self.seat("buyer", "next=", "due=2026-10-19")
        self.assertNotIn("seat_step_overdue", self.found())

    def test_one_thread_snaps(self):
        self.seat("champion", "name=Michael", "stance=5", "paid=time", "via=Sarah")
        self.seat("buyer", "name=Linda", "stance=3", "via=Michael", "next=Call")
        self.assertNotIn("single_thread", self.found())
        self.seat("gatekeeper", "name=Dana", "stance=3", "via= michael ", "next=Call")
        self.assertEqual(self.text("single_thread"), "Every row on the map of Northwind leads back to one person: Michael. "
                                                     "One thread snaps. Through whom else can you get in?")
        self.seat("user", "name=Handlers", "stance=2", "via=Dana", "next=Call")
        self.assertNotIn("single_thread", self.found())
        self.seat("user", "via=Sarah")
        self.seat("gatekeeper", "via=Sarah")
        self.seat("buyer", "via=Sarah")
        self.assertIn("leads back to one person: Sarah.", self.text("single_thread"))

    def test_a_direct_line_to_more_than_one_figure(self):
        self.seat("champion", "name=Michael", "stance=3", "next=Call")
        self.seat("buyer", "name=Linda", "stance=2", "next=Call")
        self.assertNotIn("one_contact", self.found())
        self.facts("meetings=2")
        self.assertEqual(self.text("one_contact"),
                         "After 2 meetings you have a direct line to one figure at most at Northwind. Everything you know passes "
                         "through one filter. Whom will the champion bring in, and for what reason?")
        self.seat("buyer", "stance=3")
        self.assertNotIn("one_contact", self.found())

    def test_the_champion_test(self):
        self.assertNotIn("champion_untested", self.found())
        self.seat("champion", "name=Michael", "stance=3", "next=Call")
        self.assertEqual(self.text("champion_untested"),
                         "The champion at Northwind has not been tested on: Personal pain, Access to the economic buyer, "
                         "Something to gain, Delivered something small that cost them. What is the answer to each?")
        self.facts("champion_pain=yes", "champion_access=no", "champion_delivers=no")
        self.assertEqual(self.text("champion_untested"),
                         "The champion at Northwind has not been tested on: Something to gain. What is the answer to each?")
        self.assertEqual(self.text("supporter_not_champion"),
                         "The champion at Northwind lacks: Access to the economic buyer. By the guide a real champion meets all "
                         "three, and two out of three is a supporter. Who is the deal built on?")
        self.assertIn("That is a Talker, not a Mobilizer.".lower(), self.text("champion_talker").lower())
        self.facts(*TESTED)
        self.assertEqual(set(self.found()) & {"champion_untested", "supporter_not_champion", "champion_talker"}, set())
        self.seat("champion", "name=", "vacant=yes")
        self.facts("champion_gain=no", "champion_delivers=no")
        self.assertEqual(set(self.found()) & {"champion_untested", "supporter_not_champion", "champion_talker"}, set())

    def test_a_personal_blocker_is_a_weak_one(self):
        self.facts("blocker_kind=organizational")
        self.assertNotIn("blocker_personal", self.found())
        self.facts("blocker_kind=personal")
        entry = [row for row in self.check("he")[1]["findings"] if row["code"] == "blocker_personal"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", "החוסם אצל Northwind סומן כאישי: משאבי אנוש או מנהל ביניים. ההתנגדות אישית ולא ארגונית, "
                                  "והמהלך הוא להתחבר לדחיפה של ההנהלה לפריון."))
        self.refused("facts", "--lead", self.lead, "blocker_kind=loud")

    def test_before_a_proof_of_value_the_users_are_met_and_everyone_is_aligned(self):
        self.seat("user", "name=Handlers", "stance=2", "next=Walkthrough")
        self.assertEqual(set(self.found()) & {"users_before_proof", "no_alignment_meeting"}, set())
        self.stage("pov")
        self.assertIn("The Proof of Value at Northwind has started, and the users have not been met.", self.text("users_before_proof"))
        self.assertIn("There is no date for an alignment meeting at Northwind.", self.text("no_alignment_meeting"))
        self.seat("user", "stance=3")
        self.facts("aligned_on=2026-10-15")
        self.assertEqual(set(self.found()) & {"users_before_proof", "no_alignment_meeting"}, set())
        self.seat("user", "name=", "vacant=yes")
        self.assertNotIn("users_before_proof", self.found())

    def test_after_three_meetings_there_is_one_written_story_a_plan_and_a_mapped_paper_process(self):
        late = {"no_written_story", "no_plan", "paper_not_mapped"}
        self.facts("meetings=2")
        self.assertEqual(set(self.found()) & late, set())
        self.facts("meetings=3")
        self.assertEqual(set(self.found()) & late, late)
        self.assertTrue(self.text("no_written_story").startswith("After 3 meetings there is no single written version"))
        self.assertTrue(self.text("no_plan").startswith("After 3 meetings there is no Mutual Action Plan at Northwind."))
        self.assertIn('"Once there\'s a verbal yes, what has to happen before a contract gets signed here', self.text("paper_not_mapped"))
        self.facts("story_written=no", "paper_mapped=no")
        self.assertEqual(set(self.found()) & late, late)
        self.facts("story_written=yes", "paper_mapped=yes")
        self.step("what=Agree on the measure", "theirs=Michael", "due=2026-11-01")
        self.assertEqual(set(self.found()) & late, set())

    def test_a_lead_beyond_scope_is_noted(self):
        self.ok("lead", "--write", "--id", self.lead, "beyond=large")
        payload = self.check()[1]
        self.assertEqual((payload["findings"][0]["code"], payload["findings"][0]["severity"]), ("beyond_scope", "note"))
        self.assertIn("An organization of more than 5,000 employees", payload["findings"][0]["text"])


class LightTest(CoalitionCase):
    def test_the_sample_map_of_the_guide_is_yellow(self):
        self.sample()
        code, payload = self.check()
        self.assertEqual((code, payload["color"], payload["light"], payload["since"]),
                         (1, "yellow", "Yellow, do not count, decide within 14 days", self.TODAY))
        self.assertEqual((payload["lead"], payload["name"], payload["meetings"]), (self.lead, "Northwind", 3))
        self.assertEqual([row["id"] for row in payload["conditions"] if row["holds"]], ["yellow1", "yellow2"])
        self.assertEqual(payload["conditions"][5], {"id": "yellow1", "color": "yellow", "holds": True,
                                                    "text": "Champion at level 5, economic buyer at level 3 or below."})
        self.assertEqual(payload["mapped"], ["all seven rows filled", "champion and economic buyer at level 5",
                                             "technical gatekeeper and procurement at least level 3"])
        self.assertEqual(codes(payload["findings"])[:3], ["deal_yellow", "yellow_signs", "green_missing"])
        self.assertEqual([entry["severity"] for entry in payload["findings"][:3]], ["ask", "note", "note"])
        self.assertEqual(payload["findings"][0]["text"],
                         "Yellow: Northwind is not counted. By the guide you decide within 14 days: what will move it to green, "
                         "and when do you part ways if not?")
        self.assertEqual(payload["findings"][1]["text"],
                         "Yellow signs at Northwind: Champion at level 5, economic buyer at level 3 or below, Technical gatekeeper "
                         "or procurement still unmet after three meetings.")
        self.assertTrue(payload["findings"][2]["text"].startswith(
            "Missing for green at Northwind: Champion and economic buyer at level 5 on the map (paid in currency), Technical"))
        self.assertEqual(codes(payload["findings"])[3:], ["rows_empty", "rows_unaware", "single_thread", "champion_untested",
                                                          "no_written_story", "no_plan", "paper_not_mapped"])
        self.assertEqual([(row["id"], row["met"]) for row in payload["threads"]],
                         [("gatekeeper", True), ("buyer", True), ("user", False)])
        self.assertEqual(payload["threads"][2]["text"], "End user")
        self.assertEqual(payload["seats"][0]["level"], 5)
        self.assertEqual(self.check("he")[1]["light"], "צהוב, לא לספור, להכריע תוך 14 יום")

    def test_a_deal_is_green_when_every_green_condition_holds(self):
        self.green()
        code, payload = self.check()
        self.assertEqual((code, payload["color"], payload["mapped"]), (0, "green", []))
        self.assertEqual([row["id"] for row in payload["conditions"] if row["holds"]], ["green1", "green2", "green3", "green4", "green5"])
        self.assertEqual(codes(payload["findings"]), ["deal_green"])
        self.assertEqual((payload["findings"][0]["severity"], payload["findings"][0]["text"]),
                         ("note", "Green: Northwind is a live deal by the map. This is the classification that goes into the "
                                  "pipeline shown to investors."))
        self.assertEqual(payload["plan"], {"rows": 2, "late": 0, "on_time": 1})

    def test_each_green_condition_is_needed(self):
        breaks = [("green1", lambda: self.seat("buyer", "stance=4"), lambda: self.seat("buyer", "stance=5")),
                  ("green1", lambda: self.seat("champion", "stance=4"), lambda: self.seat("champion", "stance=5")),
                  ("green2", lambda: self.facts("open_veto=yes"), lambda: self.facts("open_veto=no")),
                  ("green2", lambda: self.seat("gatekeeper", "stance=2"), lambda: self.seat("gatekeeper", "stance=3")),
                  ("green2", lambda: self.seat("procurement", "stance=2"), lambda: self.seat("procurement", "stance=3")),
                  ("green3", lambda: self.facts("blocker_neutralized=no"), lambda: self.facts("blocker_neutralized=yes")),
                  ("green4", lambda: self.facts("plan_approved=no"), lambda: self.facts("plan_approved=yes")),
                  ("green4", lambda: self.ok("step", "--lead", self.lead, "--write", "--id", "M2", "theirs="),
                   lambda: self.ok("step", "--lead", self.lead, "--write", "--id", "M2", "theirs=Dana")),
                  ("green4", lambda: self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "done_on=2026-10-11"),
                   lambda: self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "done_on=2026-10-10")),
                  ("green5", lambda: self.facts("budget_year="), lambda: self.facts("budget_year=2027")),
                  ("green5", lambda: self.facts("budget_line="), lambda: self.facts("budget_line=Claims tooling")),
                  ("green5", lambda: self.facts("budget_owner="), lambda: self.facts("budget_owner=Linda"))]
        self.green()
        for condition, breaking, mending in breaks:
            breaking()
            payload = self.check()[1]
            self.assertEqual(payload["color"], "yellow", condition)
            self.assertNotIn(condition, self.held(), condition)
            self.assertIn("green_missing", codes(payload["findings"]), condition)
            mending()
            self.assertEqual(self.check()[1]["color"], "green", condition)

    def test_green_needs_the_founder_to_say_there_is_no_open_veto(self):
        self.green()
        data = self.saved()
        del data["coalition"]["deals"][self.lead]["open_veto"]
        state.save(self.state, data)
        self.assertEqual((self.check()[1]["color"], "green2" in self.held()), ("yellow", False))

    def test_a_verified_vacant_row_counts_as_filled(self):
        self.green()
        self.seat("gatekeeper", "name=", "vacant=yes")
        self.seat("blocker", "name=", "vacant=yes")
        self.facts("blocker_neutralized=no")
        payload = self.check()[1]
        self.assertEqual((payload["color"], payload["mapped"]), ("green", []))
        self.seat("blocker", "vacant=no")
        payload = self.check()[1]
        self.assertEqual((payload["color"], payload["mapped"]), ("yellow", ["all seven rows filled", "the blocker identified by name"]))
        self.assertNotIn("green3", self.held())
        self.seat("blocker", "name=Tom", "stance=1")
        self.assertEqual(self.check()[1]["mapped"], [])
        self.assertNotIn("green3", self.held())

    def test_a_yellow_sign_keeps_a_deal_from_green(self):
        self.green()
        self.step("what=Budget approval", "theirs=Linda", "due=2026-10-19", "figures=finance")
        code, payload = self.check()
        self.assertEqual((code, payload["color"]), (1, "yellow"))
        self.assertEqual(codes(payload["findings"]), ["deal_yellow", "yellow_signs", "step_overdue"])
        self.assertEqual(payload["findings"][1]["text"],
                         "Yellow signs at Northwind: MAP exists but one milestone has already passed without an update.")
        self.assertEqual(payload["plan"], {"rows": 3, "late": 1, "on_time": 1})

    def test_each_yellow_sign(self):
        self.sample()
        self.assertEqual(self.held(), {"yellow1", "yellow2"})
        self.seat("buyer", "stance=4")
        self.assertNotIn("yellow1", self.held())
        self.seat("buyer", "stance=3")
        self.seat("champion", "stance=4")
        self.assertNotIn("yellow1", self.held())
        self.facts("meetings=2")
        self.assertNotIn("yellow2", self.held())
        self.facts("meetings=3")
        self.seat("procurement", "name=Paul", "stance=3")
        self.assertNotIn("yellow2", self.held())
        self.seat("gatekeeper", "stance=2")
        self.assertIn("yellow2", self.held())

    def test_budget_that_will_come_is_yellow_until_it_has_a_line_an_owner_and_a_year(self):
        self.facts("budget_promised=yes", "budget_line=Claims tooling", "budget_owner=Linda")
        self.assertIn("yellow4", self.held())
        self.facts("budget_year=2027")
        self.assertEqual(self.held() & {"yellow4", "green5"}, {"green5"})
        self.facts("budget_promised=no", "budget_year=")
        self.assertEqual(self.held() & {"yellow4", "green5"}, set())

    def test_a_milestone_that_passed_with_no_update(self):
        self.step("what=Security review", "theirs=Dana", "due=" + self.TODAY)
        self.assertNotIn("yellow3", self.held())
        self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "due=2026-10-19")
        self.assertIn("yellow3", self.held())
        self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "blocker=Legal backlog")
        self.assertNotIn("yellow3", self.held())
        self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "blocker=", "done_on=2026-10-20")
        self.assertNotIn("yellow3", self.held())

    def test_each_red_sign(self):
        signs = [("red2", ["champion_slowed=yes"], ["champion_slowed=no"]),
                 ("red3", ["buyer_postponed=2"], ["buyer_postponed=1"]),
                 ("red4", ["blocker_veto=yes"], ["blocker_veto=no"]),
                 ("red5", ["proof_success=2026-09-19"], ["proof_success=2026-09-20"]),
                 ("red5", ["proof_success=2026-09-01"], ["commercial_step=Order form sent"])]
        self.green()
        for condition, breaking, mending in signs:
            self.facts(*breaking)
            code, payload = self.check()
            self.assertEqual((code, payload["color"], payload["light"]), (1, "red", "Red, close with respect and move on"), condition)
            self.assertIn(condition, self.held())
            self.assertEqual(codes(payload["findings"]), ["deal_red"])
            self.facts(*mending)
            self.assertEqual(self.check()[1]["color"], "green", breaking)
        self.facts("buyer_postponed=3", "blocker_veto=yes")
        entry = self.check()[1]["findings"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("ask", "Red: The economic buyer cancelled or postponed twice, A blocker with a real veto that cannot be "
                                 "neutralized. By the guide you close with respect and move on. Do you close Northwind, or has "
                                 "something on the map changed?"))

    def test_red_comes_before_yellow(self):
        self.sample()
        self.facts("champion_slowed=yes")
        payload = self.check()[1]
        self.assertEqual((payload["color"], codes(payload["findings"])[:2]), ("red", ["deal_red", "rows_empty"]))
        self.assertEqual(payload["findings"][0]["params"]["signs"],
                         "The champion stops bringing people in or replies at less than half the previous pace")

    def test_a_great_meeting_does_not_change_the_colour(self):
        self.sample()
        for day in ("2026-10-18", "2026-10-19"):
            self.ok("talk", "--write", "--add", "lead=" + self.lead, "date=" + day, "with=Linda", "did=A great meeting",
                    stdin="They loved the demo", *["--stdin"])
        self.assertEqual(self.check()[1]["color"], "yellow")

    def test_yellow_is_decided_within_fourteen_days(self):
        self.sample()
        self.assertEqual(self.check(today="2026-10-25")[1]["since"], "2026-10-25", "nothing was saved")
        self.assertEqual(self.check(write=True)[1]["since"], self.TODAY)
        self.assertEqual(self.saved()["coalition"]["lights"], {self.lead: {"color": "yellow", "since": self.TODAY}})
        code, payload = self.check(today="2026-11-03", write=True)
        self.assertEqual((payload["since"], "yellow_overdue" in codes(payload["findings"])), (self.TODAY, False))
        code, payload = self.check(today="2026-11-04")
        self.assertEqual(payload["since"], self.TODAY)
        entry = [row for row in payload["findings"] if row["code"] == "yellow_overdue"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("ask", "The deal with Northwind has been yellow for 15 days. The guide gives 14 days to decide. "
                                 "What is the decision?"))
        self.facts("champion_slowed=yes")
        payload = self.check(today="2026-11-04", write=True)[1]
        self.assertEqual((payload["color"], payload["since"]), ("red", "2026-11-04"))
        self.assertNotIn("yellow_overdue", codes(payload["findings"]))
        self.facts("champion_slowed=no")
        self.assertEqual(self.check(today="2026-11-20")[1]["since"], "2026-11-20")

    def test_only_a_green_deal_is_counted(self):
        self.assertEqual(self.ok("deals"), dict(self.ok("deals"), deals=[], counted=[], findings=[]))
        self.green()
        self.check(write=True)
        other = self.add_lead("Bolt", today="2026-10-02")
        self.add_lead("Core", today="2026-10-03")
        self.ok("seat", "--lead", other, "--figure", "champion", "--write", "name=Ann", "stance=3")
        payload = self.ok("deals", "--lang", "en", "--today", "2026-10-22")
        self.assertEqual(payload["deals"],
                         [{"lead": self.lead, "name": "Northwind", "color": "green", "light": "Green, a live deal",
                           "since": self.TODAY, "empty": 0, "mapped": True},
                          {"lead": other, "name": "Bolt", "color": "yellow", "light": "Yellow, do not count, decide within 14 days",
                           "since": "2026-10-22", "empty": 6, "mapped": False}])
        self.assertEqual(payload["counted"], ["Northwind"])
        self.seat("blocker", "name=", "stance=1")
        row = self.ok("deals")["deals"][0]
        self.assertEqual((row["color"], row["mapped"], row["empty"]), ("yellow", False, 1))


class ObjectionTest(CoalitionCase):
    def test_an_objection_is_filed_as_it_was_heard(self):
        filed = self.objection("figure=gatekeeper", "kind=risk", "topic=SOC 2", "date=2026-10-14", "heard=direct",
                               said="You don't have SOC 2.\n")
        self.assertEqual(filed, {"id": "O1", "figure": "gatekeeper", "kind": "risk", "topic": "SOC 2", "date": "2026-10-14",
                                 "heard": "direct", "said": "You don't have SOC 2.", "created": self.TODAY})
        for missing in ("figure", "kind", "topic", "date", "heard"):
            pairs = [pair for pair in ("figure=buyer", "kind=risk", "topic=Budget", "date=2026-10-14", "heard=direct")
                     if not pair.startswith(missing)]
            self.assertIn(missing + " is required", self.refused("objection", "--lead", self.lead, "--add", *pairs))
        for pair in ("figure=cfo", "kind=mood", "heard=rumour", "answered_in=song", "date=soon"):
            self.refused("objection", "--lead", self.lead, "--id", "O1", pair)
        self.assertEqual(self.check()[1]["topics"], [{"topic": "SOC 2", "count": 1}])
        self.assertEqual(set(self.found()) & {"objection_relayed", "answer_wrong_form", "answer_without_step", "objection_third_time"}, set())

    def test_an_objection_not_heard_from_its_source(self):
        self.objection("figure=procurement", "kind=risk", "topic=Vendor size", "date=2026-10-14", "heard=relayed")
        self.assertIn("yellow5", self.held())
        self.assertEqual(self.text("objection_relayed"),
                         'You heard the objection "Vendor size" (Procurement & Legal) through someone else, not from its source. '
                         "What reason will you offer the champion so you can hear it directly?")
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "settled=yes")
        self.assertNotIn("yellow5", self.held())
        self.assertNotIn("objection_relayed", self.found())
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "settled=no", "heard=direct")
        self.assertNotIn("yellow5", self.held())
        self.assertNotIn("objection_relayed", self.found())

    def test_an_answer_is_given_in_the_figures_currency(self):
        self.objection("figure=gatekeeper", "kind=risk", "topic=SOC 2", "date=2026-10-14", "heard=direct", "answered_in=promise",
                       "step=Send the pen test report", "step_due=2026-10-25")
        self.assertEqual(self.text("answer_wrong_form"),
                         'The answer to "SOC 2" (The Technical Gatekeeper (IT / Security / Data)) was given as: A promise. This '
                         "figure's currency: A document or paper. The right answer in the wrong language is not an answer. "
                         "What will you bring?")
        self.assertIn("ניתנה בצורת: הבטחה. המטבע של הפיגורה הזאת: מסמך או נייר.", self.text("answer_wrong_form", "he"))
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "answered_in=written")
        self.assertNotIn("answer_wrong_form", self.found())
        self.objection("figure=champion", "kind=priority", "topic=Timing", "date=2026-10-14", "heard=direct", "answered_in=promise",
                       "step=Send the one-pager")
        self.assertNotIn("answer_wrong_form", self.found())

    def test_an_answer_ends_in_a_step(self):
        self.objection("figure=buyer", "kind=priority", "topic=Budget", "date=2026-10-14", "heard=direct")
        self.assertNotIn("answer_without_step", self.found())
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "answered_in=number", "answer=Under the approval threshold")
        self.assertEqual(self.text("answer_without_step"),
                         'The objection "Budget" (The Economic Buyer) was answered with no step and no date. An objection without '
                         "a step comes back. What is the step, and by when?")
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "settled=yes")
        self.assertNotIn("answer_without_step", self.found())
        self.ok("objection", "--lead", self.lead, "--write", "--id", "O1", "settled=no", "step=Send the pilot quote")
        self.assertNotIn("answer_without_step", self.found())

    def test_the_third_time_is_a_problem_on_the_map(self):
        for index, topic in enumerate(("SOC 2", " soc 2", "Budget")):
            self.objection("figure=gatekeeper", "kind=risk", "topic=" + topic, "date=2026-10-1%d" % index, "heard=direct")
        self.assertNotIn("red1", self.held())
        self.assertNotIn("objection_third_time", self.found())
        self.objection("figure=buyer", "kind=risk", "topic=Soc 2", "date=2026-10-19", "heard=direct")
        code, payload = self.check()
        self.assertEqual((code, payload["color"]), (1, "red"))
        self.assertEqual(payload["topics"], [{"topic": "SOC 2", "count": 3}, {"topic": "Budget", "count": 1}])
        self.assertEqual(payload["findings"][0]["text"],
                         "Red: The same objection returns for the third time. By the guide you close with respect and move on. "
                         "Do you close Northwind, or has something on the map changed?")
        entry = [row for row in payload["findings"] if row["code"] == "objection_third_time"]
        self.assertEqual(len(entry), 1)
        self.assertTrue(entry[0]["text"].startswith(
            'The objection "SOC 2" was heard 3 times at Northwind. The third time it is a problem on the map, not in the argument:'))
        self.assertEqual(entry[0]["severity"], "ask")

    def test_the_kit_the_champion_forwards(self):
        self.seat("buyer", "name=Linda, VP Operations", "stance=3")
        for answer in ("Runway and paying customers", ""):
            self.objection("figure=buyer", "kind=risk", "topic=Vendor risk", "date=2026-10-14", "heard=direct", "answer=" + answer)
        self.objection("figure=user", "kind=information", "topic=Training", "date=2026-10-15", "heard=direct")
        payload = self.ok("kit", "--lead", self.lead, "--lang", "en")
        self.assertEqual([(item["id"], item["figure"], item["recipient"]) for item in payload["items"]],
                         [("one_pager", "buyer", "Linda, VP Operations"), ("security_summary", "gatekeeper", None), ("demo", "user", None),
                          ("budget_line", "finance", None), ("faq", None, None)])
        self.assertEqual((payload["items"][0]["text"], payload["items"][0]["to"]), ("The Internal One-Pager", "The economic buyer"))
        self.assertEqual([row["text"] for row in payload["rules"]],
                         ["Written in the champion's voice, not yours", "Every number in it is real", "Updated after every meeting"])
        self.assertEqual(payload["faq"], [{"topic": "Vendor risk", "count": 2}])
        self.assertEqual(payload["answers"], [{"topic": "Vendor risk", "figure": "The Economic Buyer", "answer": "Runway and paying customers"}])
        self.assertEqual(payload["findings"], [])


class PlanTest(CoalitionCase):
    def plan(self, lang="en", today=None):
        return self.run_text("plan", "--lead", self.lead, "--lang", lang, *(["--today", today] if today else []))

    def test_a_row_is_done_blocked_late_or_open_in_that_order(self):
        self.step("what=Agree on the measure", "ours=Scope document", "theirs=Michael", "due=2026-10-10", "done_on=2026-10-12",
                  "blocker=Was stuck")
        self.step("what=Security review", "theirs=Dana", "due=2026-10-15", "blocker=Legal backlog")
        self.step("what=Budget approval", "theirs=Linda", "due=2026-10-19")
        self.step("what=Kickoff", "theirs=Michael", "due=2026-10-20")
        code, out, _ = self.plan()
        self.assertEqual(code, 1)
        self.assertEqual(out, "# Mutual Action Plan: Northwind\n\nAs of 2026-10-20.\n\n"
                              "| # | What | Our side | Your side | Target date | Status |\n| --- | --- | --- | --- | --- | --- |\n"
                              "| 1 | Agree on the measure | Scope document | Michael | 2026-10-10 | Done |\n"
                              "| 2 | Security review |  | Dana | 2026-10-15 | Blocked |\n"
                              "| 3 | Budget approval |  | Linda | 2026-10-19 | Passed with no update |\n"
                              "| 4 | Kickoff |  | Michael | 2026-10-20 | Open |\n")
        payload = self.check()[1]
        self.assertEqual(payload["plan"], {"rows": 4, "late": 1, "on_time": 0})
        asked = {entry["code"]: entry["text"] for entry in payload["findings"]}
        self.assertEqual(asked["step_blocked"], 'The row "Security review" in the plan is blocked: Legal backlog. Who can unblock it?')
        self.assertEqual(asked["step_overdue"], 'The milestone "Budget approval" passed on 2026-10-19 with no update. '
                                                "What happened, and what is the new date?")
        self.assertEqual(codes(payload["findings"])[-2:], ["step_blocked", "step_overdue"])
        hebrew = self.plan("he")[1]
        self.assertTrue(hebrew.startswith("# תוכנית פעולה משותפת (Mutual Action Plan): Northwind\n\nנכון ל-2026-10-20.\n\n"
                                          "| # | מה | הצד שלנו | הצד שלכם | תאריך יעד | סטטוס |\n"))
        self.assertIn("| 3 | Budget approval |  | Linda | 2026-10-19 | חלף בלי עדכון |\n", hebrew)

    def test_a_row_has_a_name_and_a_date(self):
        self.step("what=Security review")
        payload = self.check()[1]
        asked = {entry["code"]: entry for entry in payload["findings"] if entry["code"].startswith("step_")}
        self.assertEqual(sorted(asked), ["step_without_date", "step_without_name"])
        self.assertEqual(asked["step_without_name"]["text"], 'The row "Security review" in the plan has no name on their side. '
                                                             "A plan without names is a wish list. Who owns it on their side?")
        self.assertEqual(asked["step_without_date"]["text"], 'The row "Security review" in the plan has no target date. By when?')
        self.assertEqual({entry["severity"] for entry in asked.values()}, {"ask"})
        self.assertEqual(self.plan()[0], 1)
        self.ok("step", "--lead", self.lead, "--write", "--id", "M1", "done_on=2026-10-18")
        self.assertEqual([code for code in self.found() if code.startswith("step_")], [])
        self.assertEqual(self.plan()[0], 0)
        self.assertIn("what is required", self.refused("step", "--lead", self.lead, "--add", "theirs=Dana"))

    def test_an_empty_plan_is_a_page_with_no_rows(self):
        code, out, _ = self.plan()
        self.assertEqual((code, out), (0, "# Mutual Action Plan: Northwind\n\nAs of 2026-10-20.\n\n"
                                          "| # | What | Our side | Your side | Target date | Status |\n| --- | --- | --- | --- | --- | --- |\n"))

    def test_the_plan_waits_for_the_buyers_approval(self):
        self.assertNotIn("plan_not_approved", self.found())
        self.step("what=Security review", "theirs=Dana", "due=2026-11-01")
        self.assertEqual(self.text("plan_not_approved"),
                         "The Mutual Action Plan at Northwind is not yet approved by the economic buyer. When does it go to them?")
        self.facts("plan_approved=no")
        self.assertIn("plan_not_approved", self.found())
        self.facts("plan_approved=yes")
        self.assertNotIn("plan_not_approved", self.found())

    def test_a_figure_with_no_row_in_the_plan_shows_up_late(self):
        self.seat("buyer", "name=Linda", "stance=3", "next=Call")
        self.seat("gatekeeper", "name=Dana", "stance=3", "next=Call")
        self.seat("finance", "vacant=yes")
        self.assertNotIn("figures_outside_plan", self.found())
        self.step("what=Security review", "theirs=Dana", "due=2026-11-01", "figures=gatekeeper")
        entry = [row for row in self.check()[1]["findings"] if row["code"] == "figures_outside_plan"][0]
        self.assertEqual((entry["severity"], entry["text"]),
                         ("note", "Figures with no row in the Mutual Action Plan of Northwind: The Economic Buyer. A figure with no "
                                  "row shows up late, and shows up as an objection."))
        self.step("what=Budget approval", "theirs=Linda", "due=2026-11-05", "figures=buyer,finance")
        self.assertNotIn("figures_outside_plan", self.found())
        self.refused("step", "--lead", self.lead, "--add", "what=X", "figures=cfo")

    def test_a_milestone_passed_on_time_when_it_was_done_by_its_date(self):
        self.step("what=One", "theirs=A", "due=2026-10-10", "done_on=2026-10-10")
        self.step("what=Two", "theirs=B", "due=2026-10-10", "done_on=2026-10-11")
        self.step("what=Three", "theirs=C", "done_on=2026-10-01")
        self.assertEqual(self.check()[1]["plan"], {"rows": 3, "late": 0, "on_time": 1})


class MapDocumentTest(CoalitionCase):
    def page(self, lang="en"):
        return self.run_text("map", "--lead", self.lead, "--lang", lang)

    def test_the_map_of_the_sample(self):
        self.sample()
        self.seat("finance", "name=", "vacant=yes", "next=")
        self.seat("blocker", "stance=5")
        code, out, _ = self.page()
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith(
            "# Coalition map: Northwind\n\nAs of 2026-10-20. The colour of the deal: Yellow, do not count, decide within 14 days, "
            "since 2026-10-20.\n\n"
            "| Figure | Name and role | Stance | What they care about | What we met / heard from them | Who got us to them | "
            "Next step and date |\n| --- | --- | --- | --- | --- | --- | --- |\n"
            "| The Champion | Michael, Director of Claims Ops | 5: Committed | 15 weekly hours of manual triage |  | Intro from Sarah | "
            "Forwards the one-pager to the VP, by 2026-10-24 |\n"
            "| The Economic Buyer | Linda, VP Operations | 3: Met, neutral |  | A 20-minute meeting, a question about price | Michael | "
            "Alignment meeting, by 2026-10-30 |\n"))
        self.assertIn("| Procurement & Legal | Empty |  |  |  |  | Michael checks who handles new vendors |\n", out)
        self.assertIn("| Finance / FP&A | No such figure, and verified |  |  |  |  |  |\n", out)
        self.assertIn("| The Blocker | Tom, built the manual process | 5: Committed. Counts as level 4, because no currency was recorded |  |"
                      "  |  | Ask Michael what Tom gains from success |\n", out)
        self.assertIn("\n## Why this colour\n\n- Champion at level 5, economic buyer at level 3 or below\n"
                      "- Technical gatekeeper or procurement still unmet after three meetings\n"
                      "- Missing for green: Champion and economic buyer at level 5 on the map (paid in currency)\n", out)
        self.assertIn("\n## What a full map still lacks\n\n- all seven rows filled\n- champion and economic buyer at level 5\n"
                      "- technical gatekeeper and procurement at least level 3\n\n## The stance scale\n\n"
                      "1. Unaware of us: The figure exists, has not heard your name.\n", out)
        self.assertTrue(out.endswith("5. Committed: Paid in currency: calendar time, data, an intro, a signature, budget "
                                     "(the American Playbook iron rule).\n"))
        hebrew = self.page("he")[1]
        self.assertTrue(hebrew.startswith("# מפת קואליציה: Northwind\n\nנכון ל-2026-10-20. צבע העסקה: צהוב, לא לספור, להכריע תוך "
                                          "14 יום, מאז 2026-10-20.\n\n| פיגורה | שם ותפקיד | עמדה | מה אכפת לו | מה פגשנו / שמענו ממנו | "
                                          "מי הביא אותנו אליו | הצעד הבא ותאריך |\n"))
        self.assertIn("| הרכש והמשפטי (Procurement / Legal) | ריק |", hebrew)
        self.assertIn("| אין פיגורה כזו, וזה מאומת |", hebrew)
        self.assertIn("- חסר לירוק: תקציב מזוהה בשם (שורה, בעלים, שנה)\n", hebrew)
        self.assertIn("| 5: מחויב. נספר כדרגה 4, כי לא נרשם מטבע |", hebrew)

    def test_the_map_of_a_green_deal(self):
        self.green()
        code, out, _ = self.page()
        self.assertEqual(code, 0)
        self.assertIn("The colour of the deal: Green, a live deal, since 2026-10-20.", out)
        self.assertIn("\n## Why this colour\n\nEvery green condition holds, and there is no yellow or red sign.\n\n"
                      "## What a full map still lacks\n\nThe map is full.\n\n## The stance scale\n", out)
        self.assertIn("| The End User | user person | 3: Met, neutral |  |  | Ann | Call, by 2026-11-15 |\n", out)

    def test_the_map_says_since_when_the_deal_has_its_colour(self):
        self.sample()
        self.check(write=True)
        out = self.run_text("map", "--lead", self.lead, "--lang", "en", "--today", "2026-10-28")[1]
        self.assertIn("As of 2026-10-28. The colour of the deal: Yellow, do not count, decide within 14 days, since 2026-10-20.", out)
        target = self.folder + "/map.md"
        code, payload = self.run_json("map", "--lead", self.lead, "--out", target)
        self.assertEqual((code, payload["out"]), (1, target))
        with open(target, encoding="utf-8") as handle:
            self.assertTrue(handle.read().startswith("# מפת קואליציה: Northwind\n"))


if __name__ == "__main__":
    unittest.main()
