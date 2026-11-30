"""bizdev-cbo: which skill runs when, by the kind of customer and the stage of the venture."""

import copy
import os
import unittest

from helpers import SHARED, SkillWorkspace, call_json, codes, engine_of, read_json, skill_folder
from test_guide import load_tool

build = load_tool("build")
NINE = ["icp-friction", "direct-sales", "sales-call", "coalition-selling", "proof-of-value", "pricing-pincer",
        "funnel-pipeline", "indirect-gtm", "advisory-board"]
ROUTES = {
    ("sme", "first"): ("sme_first", "A partnership for building fast", ["icp-friction", "sales-call", "proof-of-value", "pricing-pincer"]),
    ("enterprise", "first"): ("enterprise_first", "Building a strategic coalition",
                              ["sales-call", "sales-call", "coalition-selling", "proof-of-value"]),
    ("sme", "infra"): ("infra", "From learning to a fixed process", ["funnel-pipeline", "direct-sales"]),
    ("enterprise", "infra"): ("infra", "From learning to a fixed process", ["funnel-pipeline", "direct-sales"]),
    ("sme", "growth"): ("sme_growth", "A sales machine", ["funnel-pipeline", "pricing-pincer", "sales-call"]),
    ("enterprise", "growth"): ("enterprise_growth", "Selling complex solutions",
                               ["coalition-selling", "pricing-pincer", "funnel-pipeline", "indirect-gtm"]),
}


def main_of(skill):
    """The command line of another skill of the plugin."""
    if build.uses_kit(skill):
        return engine_of(skill, build.SKILLS[skill]).main
    from pincer_engine import cli
    return cli.main


class CboCase(SkillWorkspace):
    SKILL, PACKAGE = "bizdev-cbo", "cbo_engine"

    def situation(self, kind=None, stage=None):
        pairs = ["venture.customer_type=" + kind] if kind else []
        self.ok("set", "--write", *(pairs + (["venture.stage=" + stage] if stage else [])))

    def start(self, *pairs):
        return self.ok("start", "--write", *pairs)["record"]

    def view(self, command, lang="en"):
        return self.run_json(command, "--lang", lang)

    def found(self, command="route", severity=None):
        return codes(self.view(command)[1]["findings"], severity)

    def texts(self, command="route", lang="en"):
        return {entry["code"]: entry["text"] for entry in self.view(command, lang)[1]["findings"]}

    def other(self, skill, *argv):
        """Another skill works on the same venture file."""
        code, payload = call_json(main_of(skill), list(argv) + ["--state", self.state, "--write"])
        self.assertEqual(code, 0, payload)
        return payload

    def leave(self, skill):
        """Another skill records one answer of its own interview, which is the least a skill leaves in the file."""
        first = read_json(os.path.join(skill_folder(skill), "data", "interview.json"))["questions"][0]["id"]
        self.other(skill, "answer", "--id", first, "--text", "An answer")


class TablesTest(CboCase):
    def test_the_nine_skills_and_where_each_keeps_its_data(self):
        skills = self.ok("skills", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in skills], NINE)
        self.assertEqual(sorted(NINE + ["bizdev-cbo"]), sorted(build.SKILLS))
        self.assertEqual((skills[0]["text"], skills[4]["text"], skills[8]["text"]), ("ICP and market friction", "Proof of Value", "Advisory Board"))
        self.assertEqual(skills[5]["does"], "A floor from the full cost, a ceiling from the customer's economic value, and the corridor "
                                            "between them. The founder picks the price.")
        self.assertEqual(self.ok("skills")["items"][8]["text"], "בורד יועצים")
        for row in skills:
            section = engine_of(row["id"], build.SKILLS[row["id"]]).SKILL.section if build.uses_kit(row["id"]) else "pricing"
            self.assertEqual(row["section"], section, row["id"])
        self.assertTrue(self.refused("stages").startswith("usage: cbo"))

    def test_the_tables_are_checked_against_themselves(self):
        problems = self.engine.data_problems
        self.assertEqual(problems(self.tables, SHARED, {}), [])
        broken = copy.deepcopy(self.tables)
        broken["routes"][0]["when"] = [{"path": "stage", "op": "eq"}]
        broken["side_routes"][1]["when"][0]["op"] = "about"
        broken["routes"][1]["steps"][0]["skill"] = "nobody"
        self.assertEqual(problems(broken, SHARED, {}), ["row sme_first in routes compares with nothing", "row door in side_routes has a broken condition"])

    def test_every_skill_named_is_listed_and_every_skill_listed_is_on_a_route(self):
        problems = self.engine.data_problems
        broken = copy.deepcopy(self.tables)
        broken["routes"][0]["steps"][0]["skill"] = "icp"
        broken["routes"][1]["notes"][2]["skill"] = "pricing"
        broken["side_routes"][0]["skill"] = "indirect"
        self.assertEqual(problems(broken, SHARED, {}), ["a route names a skill that is not listed: icp", "a route names a skill that is not listed: indirect",
                                                         "a route names a skill that is not listed: pricing", "a listed skill is on no route: icp-friction"])
        lonely = copy.deepcopy(self.tables)
        lonely["routes"][2]["steps"] = lonely["routes"][2]["steps"][:1]
        self.assertEqual(problems(lonely, SHARED, {}), [])
        lonely["skills"].append(dict(lonely["skills"][0], id="tenth"))
        self.assertEqual(problems(lonely, SHARED, {}), ["a listed skill is on no route: tenth"])
        noted = copy.deepcopy(self.tables)
        noted["skills"].append(dict(noted["skills"][0], id="tenth"))
        noted["routes"][1]["notes"][1]["skill"] = "tenth"
        self.assertEqual(problems(noted, SHARED, {}), [])

    def test_every_situation_has_exactly_one_route(self):
        problems = self.engine.data_problems
        gap = copy.deepcopy(self.tables)
        gap["routes"][1]["when"][0]["value"] = "corporate"
        self.assertEqual(problems(gap, SHARED, {}), ["the routes do not cover enterprise at first exactly once"])
        twice = copy.deepcopy(self.tables)
        twice["routes"][3]["when"] = twice["routes"][3]["when"][1:]
        self.assertEqual(problems(twice, SHARED, {}), ["the routes do not cover enterprise at growth exactly once"])

    def test_the_companion_and_the_approach_follow_the_shared_lists(self):
        problems = self.engine.data_problems
        broken = copy.deepcopy(self.tables)
        broken["companion"].reverse()
        broken["approach"][0]["of"] = "smb"
        broken["middle"] = []
        self.assertEqual(problems(broken, SHARED, {}), ["the companion table does not follow the stages of a venture",
                                                         "a line of the approach is for a situation that does not exist: smb",
                                                         "a situation has no line of the approach: infra"])


class RouteTest(CboCase):
    def test_a_new_venture_is_asked_the_two_questions_and_the_condition(self):
        code, payload = self.view("route")
        self.assertEqual(code, 1)
        self.assertEqual((payload["customer_type"], payload["stage"], payload["route"], payload["steps"], payload["next"], payload["sides"]),
                         (None, None, None, [], None, []))
        self.assertEqual(payload["approach"], {"customer_type": [], "stage": []})
        self.assertEqual(payload["companion"], {"skill": "direct-sales", "name": "Direct sales", "role": None})
        self.assertEqual(codes(payload["findings"]), ["no_customer_type", "no_stage", "product_unknown"])
        self.assertEqual([entry["severity"] for entry in payload["findings"]], ["ask", "ask", "ask"])
        self.assertEqual(self.texts(), {
            "no_customer_type": "Who is the main customer: a small customer or a large one? This is the first question of the routing.",
            "no_stage": "Which stage is the venture at: first customers, growth infrastructure or growth? This is the second question of the routing.",
            "product_unknown": "Is there an initial product a customer can try? Every route assumes there is."})
        self.assertEqual(self.texts(lang="he")["no_stage"],
                         "באיזה שלב המיזם: לקוחות ראשוניים, תשתית לצמיחה או צמיחה? זו השאלה השנייה של הניתוב.")

    def test_one_answer_is_not_yet_a_route(self):
        self.situation("sme")
        code, payload = self.view("route")
        self.assertEqual((code, payload["customer_type"], payload["stage"], payload["route"]), (1, "sme", None, None))
        self.assertEqual(codes(payload["findings"]), ["no_stage", "product_unknown"])
        self.assertEqual([line["label"] for line in payload["approach"]["customer_type"]], ["The characteristic", "The approach", "The risk"])
        self.assertEqual(payload["approach"]["stage"], [])

    def test_every_situation_leads_to_its_route(self):
        self.start("has_product=yes")
        for (kind, stage), (route, name, skills) in ROUTES.items():
            self.situation(kind, stage)
            code, payload = self.view("route")
            self.assertEqual((code, payload["customer_type"], payload["stage"]), (0, kind, stage))
            self.assertEqual((payload["route"]["id"], payload["route"]["name"]), (route, name))
            self.assertEqual([step["skill"] for step in payload["steps"]], skills)
            self.assertEqual([step["order"] for step in payload["steps"]], list(range(1, len(skills) + 1)))
            self.assertEqual(codes(payload["findings"]), ["next_step"])
            self.assertEqual(payload["next"], payload["steps"][0])

    def test_the_stage_alone_is_enough_for_the_route_between_the_two(self):
        self.situation(stage="infra")
        code, payload = self.view("route")
        self.assertEqual((code, payload["route"]["id"], payload["route"]["notes"]), (1, "infra", []))
        self.assertEqual(codes(payload["findings"]), ["no_customer_type", "product_unknown", "next_step"])
        self.assertEqual(payload["steps"], [
            {"order": 1, "skill": "funnel-pipeline", "name": "Funnel and pipeline",
             "what": "Funnel and pipeline: where leads drop, and where the effort goes", "on_file": False},
            {"order": 2, "skill": "direct-sales", "name": "Direct sales",
             "what": "Documenting the process, and the points for automation", "on_file": False}])

    def test_the_route_of_a_first_large_customer(self):
        self.situation("enterprise", "first")
        self.start("has_product=yes")
        payload = self.ok("route", "--lang", "en")
        self.assertEqual([step["what"] for step in payload["steps"]],
                         ["Research on the lead", "A sales call, in its enterprise version", "Coalition selling",
                          "A Proof of Value and the traffic light of its agreement"])
        self.assertEqual(payload["route"]["notes"], [
            {"text": "The research is there to reach the call as smart as possible: to sharpen the value proposition, and to "
                     "anticipate the objections that will come up.", "skill": "sales-call"},
            {"text": "A significant logo for the venture at the start of the road."},
            {"text": "It can be priced very low or for free, under the three conditions.", "skill": "pricing-pincer"}])
        self.assertEqual(payload["findings"][0]["severity"], "note")
        self.assertEqual(self.texts()["next_step"], 'The next step on the route "Building a strategic coalition": Research on the lead. The skill is sales-call.')
        hebrew = self.ok("route")
        self.assertEqual((hebrew["route"]["name"], hebrew["steps"][0]["name"], hebrew["steps"][0]["what"]),
                         ("בניית קואליציה אסטרטגית", "שיחת מכירה", "מחקר על הליד"))
        self.assertEqual(self.texts(lang="he")["next_step"], 'הצעד הבא במסלול "בניית קואליציה אסטרטגית": מחקר על הליד. הסקיל הוא sales-call.')

    def test_without_a_product_there_is_nothing_to_sell(self):
        self.situation("sme", "first")
        self.start("has_product=no")
        code, payload = self.view("route")
        self.assertEqual((code, payload["route"]["id"]), (1, "sme_first"))
        self.assertEqual(codes(payload["findings"]), ["no_product", "next_step"])
        self.assertEqual(self.found(severity="ask"), ["no_product"])
        self.assertEqual(self.texts()["no_product"], "With no product there is nothing to sell. Every route assumes an initial product, and it "
                                                     "is recorded that there is none yet. What can a customer try today?")
        self.start("has_product=yes")
        self.assertEqual(self.found(), ["next_step"])

    def test_the_next_step_is_the_first_skill_with_nothing_on_file(self):
        self.situation("sme", "first")
        self.start("has_product=yes")
        self.leave("icp-friction")
        payload = self.ok("route", "--lang", "en")
        self.assertEqual([step["on_file"] for step in payload["steps"]], [True, False, False, False])
        self.assertEqual(payload["next"], {"order": 2, "skill": "sales-call", "name": "Sales call", "what": "A sales call, in its SME version", "on_file": False})
        self.assertEqual(self.texts()["next_step"], 'The next step on the route "A partnership for building fast": A sales call, in its SME '
                                                    "version. The skill is sales-call.")
        self.leave("proof-of-value")
        self.assertEqual(self.ok("route")["next"]["skill"], "sales-call")
        self.leave("sales-call")
        self.assertEqual(self.ok("route")["next"]["skill"], "pricing-pincer")
        self.leave("pricing-pincer")
        payload = self.ok("route", "--lang", "en")
        self.assertEqual(([step["on_file"] for step in payload["steps"]], payload["next"]), ([True] * 4, None))
        self.assertEqual(codes(payload["findings"]), ["route_covered"])
        self.assertEqual(payload["findings"][0]["severity"], "note")
        self.assertEqual(self.texts()["route_covered"], 'Every step on the route "A partnership for building fast" already has something in the venture file.')

    def test_a_section_another_skill_wrote_to_counts_as_on_file(self):
        """Direct sales records the measure and the end date of a Proof of Value in the section of that skill."""
        self.situation("sme", "first")
        self.start("has_product=yes")
        lead = self.other("direct-sales", "lead", "--add", "name=Acme", "customer_type=sme", "channel=event", "source=cold")["added"]["id"]
        self.other("direct-sales", "proof", "--lead", lead, "kpi=Claims closed in a day", "end=2027-01-31")
        payload = self.ok("route")
        self.assertEqual([(step["skill"], step["on_file"]) for step in payload["steps"]],
                         [("icp-friction", False), ("sales-call", False), ("proof-of-value", True), ("pricing-pincer", False)])
        self.assertEqual([row["skill"] for row in self.view("status")[1]["skills"] if row["on_file"]], ["proof-of-value"])

    def test_two_steps_of_one_skill_are_on_file_together(self):
        self.situation("enterprise", "first")
        self.start("has_product=yes")
        self.leave("sales-call")
        payload = self.ok("route")
        self.assertEqual([step["on_file"] for step in payload["steps"]], [True, True, False, False])
        self.assertEqual(payload["next"]["skill"], "coalition-selling")

    def test_direct_sales_comes_with_every_stage(self):
        roles = {"first": "With the first customers, direct sales is learning.",
                 "infra": "In the growth infrastructure, direct sales turns into a fixed process.",
                 "growth": "In growth the funnel runs the process."}
        for stage, role in roles.items():
            self.situation("sme", stage)
            self.assertEqual(self.view("route")[1]["companion"], {"skill": "direct-sales", "name": "Direct sales", "role": role})
        self.assertEqual(self.view("route", "he")[1]["companion"], {"skill": "direct-sales", "name": "מכירה ישירה", "role": "בצמיחה המשפך מנהל את התהליך."})

    def test_the_approach_of_the_guide_comes_with_the_route(self):
        self.situation("sme", "growth")
        approach = self.view("route")[1]["approach"]
        self.assertEqual(approach["customer_type"][0], {"label": "The characteristic",
                                                        "text": "Fast processes and few decision makers (usually the CEO or the owner decides alone)."})
        self.assertEqual([line["label"] for line in approach["stage"]], ["The goal", "Finding leads", "Pricing", "The tactic"])
        self.assertEqual(approach["stage"][2]["text"], "Firmer, with clear licensing models (SaaS pricing, for example).")
        self.situation("enterprise", "infra")
        approach = self.view("route", "he")[1]["approach"]
        self.assertEqual([line["label"] for line in approach["customer_type"]], ["המאפיין", "הגישה", "הסיכון"])
        self.assertEqual(approach["customer_type"][2]["text"], "מחזורי מכירה ארוכים מאוד (חודשים עד שנים), אך היציבות ארוכת הטווח והתקציב גבוהים משמעותית.")
        self.assertEqual([line["label"] for line in approach["stage"]], ["השלב", "ממה בונים", "מה בונים", "ההחלטה"])
        self.assertEqual(approach["stage"][0]["text"], "בין הלקוחות הראשונים לצמיחה בונים את התשתית לצמיחה.")


class SideRouteTest(CboCase):
    def setUp(self):
        super().setUp()
        self.situation("sme", "first")

    def sides(self, lang="en"):
        return self.view("route", lang)[1]["sides"]

    def test_no_side_route_until_the_founder_names_the_need(self):
        self.start("has_product=yes")
        self.assertEqual((self.sides(), self.found()), ([], ["next_step"]))
        self.start("local_buyer=no", "missing_door=no", "missing_trust=no")
        self.assertEqual((self.sides(), self.found()), ([], ["next_step"]))

    def test_a_customer_who_buys_only_through_a_local_party(self):
        self.start("has_product=yes", "local_buyer=yes")
        self.assertEqual(self.sides(), [{"id": "local", "skill": "indirect-gtm", "name": "Indirect go-to-market",
                                         "why": "The customer buys only through a local party or an approved supplier", "on_file": False}])
        code, payload = self.view("route")
        self.assertEqual((code, codes(payload["findings"]), payload["findings"][1]["severity"]), (0, ["next_step", "side_route"], "note"))
        self.assertEqual(self.texts()["side_route"], "One more route, at any stage: The customer buys only through a local party or an approved "
                                                     "supplier. The skill is indirect-gtm.")
        self.assertEqual(self.texts(lang="he")["side_route"], "מסלול נוסף, בכל שלב: הלקוח קונה רק דרך גורם מקומי או ספק מאושר. הסקיל הוא indirect-gtm.")
        self.leave("indirect-gtm")
        self.assertEqual(self.sides("he"), [{"id": "local", "skill": "indirect-gtm", "name": "מכירה עקיפה",
                                             "why": "הלקוח קונה רק דרך גורם מקומי או ספק מאושר", "on_file": True}])

    def test_a_missing_door_opener_and_missing_credibility_each_lead_to_the_advisory_board(self):
        self.start("has_product=yes", "missing_door=yes")
        self.assertEqual([(row["id"], row["skill"], row["why"]) for row in self.sides()], [("door", "advisory-board", "A door opener is missing")])
        self.start("missing_door=no", "missing_trust=yes")
        self.assertEqual([(row["id"], row["skill"], row["why"]) for row in self.sides()], [("trust", "advisory-board", "Credibility is missing")])
        self.start("missing_door=yes", "local_buyer=yes")
        self.assertEqual([row["id"] for row in self.sides()], ["local", "door", "trust"])
        self.assertEqual(self.found(), ["next_step", "side_route", "side_route", "side_route"])
        self.assertEqual([entry["text"] for entry in self.view("route")[1]["findings"]][3],
                         "One more route, at any stage: Credibility is missing. The skill is advisory-board.")

    def test_a_side_route_does_not_wait_for_the_two_questions(self):
        self.ok("init", "--write")
        self.start("missing_trust=yes")
        code, payload = self.view("route")
        self.assertEqual((code, payload["route"], [row["id"] for row in payload["sides"]]), (1, None, ["trust"]))
        self.assertEqual(codes(payload["findings"]), ["no_customer_type", "no_stage", "product_unknown", "side_route"])


class MatrixTest(CboCase):
    def test_the_whole_table(self):
        payload = self.ok("matrix", "--lang", "en")
        self.assertEqual([(row["id"], row["name"], row["customer_type"], row["stage"]) for row in payload["routes"]], [
            ("sme_first", "A partnership for building fast", "Small customer, SMB", "First customers, design partner"),
            ("enterprise_first", "Building a strategic coalition", "Large customer, enterprise", "First customers, design partner"),
            ("infra", "From learning to a fixed process", None, "Growth infrastructure, cookie cutter"),
            ("sme_growth", "A sales machine", "Small customer, SMB", "Growth"),
            ("enterprise_growth", "Selling complex solutions", "Large customer, enterprise", "Growth")])
        self.assertEqual([[step["skill"] for step in row["steps"]] for row in payload["routes"]],
                         [ROUTES[pair][2] for pair in (("sme", "first"), ("enterprise", "first"), ("sme", "infra"), ("sme", "growth"), ("enterprise", "growth"))])
        self.assertEqual(payload["routes"][0]["steps"][3], {"order": 4, "skill": "pricing-pincer", "name": "Pricing pincer", "what": "Pricing the Proof of Value"})
        self.assertEqual(([len(row["notes"]) for row in payload["routes"]], payload["routes"][1]["notes"][1]),
                         ([0, 3, 0, 0, 0], {"text": "A significant logo for the venture at the start of the road."}))
        self.assertEqual(payload["sides"], [
            {"id": "local", "skill": "indirect-gtm", "name": "Indirect go-to-market", "why": "The customer buys only through a local party or an approved supplier"},
            {"id": "door", "skill": "advisory-board", "name": "Advisory Board", "why": "A door opener is missing"},
            {"id": "trust", "skill": "advisory-board", "name": "Advisory Board", "why": "Credibility is missing"}])
        self.assertEqual(payload["companion"], {"skill": "direct-sales", "name": "Direct sales", "roles": [
            {"id": "first", "text": "With the first customers, direct sales is learning."},
            {"id": "infra", "text": "In the growth infrastructure, direct sales turns into a fixed process."},
            {"id": "growth", "text": "In growth the funnel runs the process."}]})
        self.assertEqual(payload["findings"], [])

    def test_the_table_in_hebrew(self):
        payload = self.ok("matrix")
        self.assertEqual([(row["name"], row["customer_type"], row["stage"]) for row in payload["routes"]], [
            ("שותפות לבנייה מהירה", "לקוח קטן, SMB", "לקוחות ראשוניים, Design Partner"),
            ("בניית קואליציה אסטרטגית", "לקוח גדול, Enterprise", "לקוחות ראשוניים, Design Partner"),
            ("מלמידה לתהליך קבוע", None, "תשתית לצמיחה, Cookie Cutter"),
            ("מכונת מכירות", "לקוח קטן, SMB", "צמיחה"),
            ("מכירת פתרונות מורכבת", "לקוח גדול, Enterprise", "צמיחה")])
        self.assertEqual([step["what"] for step in payload["routes"][4]["steps"]],
                         ["מכירה קואליציונית", "תמחור: מחירון וחבילות", "משפך ופייפליין", "מכירה עקיפה, כשצריך גורם מקומי"])
        self.assertEqual((payload["sides"][1]["name"], payload["sides"][1]["why"]), ("בורד יועצים", "חסר פותח דלתות"))
        self.assertEqual((payload["companion"]["name"], payload["companion"]["roles"][1]["text"]),
                         ("מכירה ישירה", "בתשתית לצמיחה המכירה הישירה הופכת לתהליך קבוע."))


class ApproachTest(CboCase):
    def test_the_first_chapter_of_the_guide_by_situation(self):
        payload = self.ok("approach", "--lang", "en")
        self.assertEqual([(row["id"], row["name"], len(row["lines"])) for row in payload["customer_types"]],
                         [("sme", "Small customer, SMB", 3), ("enterprise", "Large customer, enterprise", 3)])
        self.assertEqual([(row["id"], row["name"], len(row["lines"])) for row in payload["stages"]],
                         [("first", "First customers, design partner", 4), ("infra", "Growth infrastructure, cookie cutter", 4), ("growth", "Growth", 4)])
        self.assertEqual(payload["stages"][0]["lines"][0], {"label": "The goal", "text": "Validation and learning (a feedback loop). Not necessarily immediate profit."})
        self.assertEqual(payload["stages"][1]["lines"][2], {"label": "What is built", "text": "A defined, fixed process, automated as far as possible: the Cookie Cutter."})
        self.assertEqual(payload["findings"], [])
        hebrew = self.ok("approach")
        self.assertEqual((hebrew["customer_types"][0]["name"], hebrew["customer_types"][0]["lines"][1]),
                         ("לקוח קטן, SMB", {"label": "הגישה", "text": 'מכירה רגשית וישירה. הדגש הוא על ROI מהיר ופשטות הטמעה. אין צורך ב"פוליטיקה ארגונית".'}))
        self.assertEqual(hebrew["stages"][2]["lines"][1], {"label": "איתור לידים", "text": "מחפשים לקוח שצריך פתרון יציב, מוכח וסקלבילי."})


class StatusTest(CboCase):
    def test_an_empty_file(self):
        code, payload = self.view("status")
        self.assertEqual((code, payload["counts"]), (0, {"leads": 0, "conversations": 0, "actions": 0}))
        self.assertEqual([(row["skill"], row["on_file"]) for row in payload["skills"]], [(name, False) for name in NINE])
        self.assertEqual(payload["skills"][2], {"skill": "sales-call", "name": "Sales call", "section": "calls", "on_file": False})
        self.assertEqual([(entry["code"], entry["severity"], entry["text"]) for entry in payload["findings"]],
                         [("nothing_on_file", "note", "No skill has anything in the venture file yet.")])
        self.assertEqual(self.texts("status", "he")["nothing_on_file"], "לאף סקיל עוד אין דבר בתיק המיזם.")

    def test_the_answers_of_the_router_itself_are_not_a_skill_on_file(self):
        self.situation("sme", "first")
        self.start("has_product=yes")
        self.ok("answer", "--write", "--id", "CB01", "--text", "Small clinics")
        self.assertEqual(self.found("status"), ["nothing_on_file"])

    def test_every_skill_that_left_something_shows(self):
        for position, skill in enumerate(NINE):
            self.leave(skill)
            payload = self.ok("status", "--lang", "he")
            self.assertEqual([row["on_file"] for row in payload["skills"]], [True] * (position + 1) + [False] * (8 - position))
            self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["skills"][8], {"skill": "advisory-board", "name": "בורד יועצים", "section": "advisory", "on_file": True})

    def test_leads_with_no_logged_effort_are_asked_about(self):
        self.other("direct-sales", "lead", "--add", "name=Acme", "customer_type=sme", "channel=event", "source=cold")
        self.assertEqual(self.found("status"), ["nothing_on_file", "effort_not_logged"])
        self.other("direct-sales", "lead", "--add", "name=Globex", "customer_type=sme", "channel=event", "source=cold")
        self.leave("direct-sales")
        code, payload = self.view("status")
        self.assertEqual((code, payload["counts"]), (1, {"leads": 2, "conversations": 0, "actions": 0}))
        self.assertEqual([(entry["code"], entry["severity"]) for entry in payload["findings"]], [("effort_not_logged", "ask")])
        self.assertEqual(self.texts("status")["effort_not_logged"],
                         "Leads on file: 2, and not one action in the effort log. Effort is logged from the first action. Which actions "
                         "were already done, and how long did each take?")
        self.assertEqual(self.texts("status", "he")["effort_not_logged"],
                         "לידים בתיק: 2, ואין אף פעולה ביומן המאמץ. המאמץ נרשם מהפעולה הראשונה. אילו פעולות כבר נעשו, וכמה זמן לקחה כל אחת?")
        self.ok("log", "--write", "--add", "date=2026-11-30", "kind=outreach", "lead=L1", "minutes=20")
        code, payload = self.view("status")
        self.assertEqual((code, payload["counts"], payload["findings"]), (0, {"leads": 2, "conversations": 0, "actions": 1}, []))

    def test_effort_with_no_lead_asks_nothing(self):
        self.ok("log", "--write", "--add", "date=2026-11-30", "kind=research", "minutes=45")
        code, payload = self.view("status")
        self.assertEqual((code, payload["counts"]["actions"], codes(payload["findings"])), (0, 1, ["nothing_on_file"]))


if __name__ == "__main__":
    unittest.main()
