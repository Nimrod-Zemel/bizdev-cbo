"""The command line, run the way the skill runs it: a separate process, isolated mode."""

import datetime
import json
import os
import py_compile
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from helpers import BANK, FIXTURES, SCRIPT, SKILL, TABLES, read_text

HOSTILE = "It's \"priced\" at $180 `per` customer $(whoami) ; rm -rf / && echo 'שלום' \\ end"


def run(*args, stdin=None, script=SCRIPT, cwd=None, flags=("-I", "-B")):
    process = subprocess.run([sys.executable] + list(flags) + [script] + list(args), input=stdin,
                             capture_output=True, text=True, encoding="utf-8", cwd=cwd)
    return process.returncode, process.stdout, process.stderr


def out(*args, **options):
    code, stdout, stderr = run(*args, **options)
    return code, json.loads(stdout) if stdout.strip() else None, stderr


class Workspace(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="pincer-test-")
        self.addCleanup(shutil.rmtree, self.folder, True)

    def path(self, name):
        return os.path.join(self.folder, name)

    def state(self, fixture="saas"):
        target = self.path("venture.json")
        shutil.copy(os.path.join(FIXTURES, fixture + ".json"), target)
        return target

    def write(self, name, document):
        with open(self.path(name), "w", encoding="utf-8") as handle:
            json.dump(document, handle, ensure_ascii=False)
        return self.path(name)


class ExitCodeTest(Workspace):
    def test_ok_ask_stop(self):
        self.assertEqual(out("corridor", "--state", self.state("saas"))[0], 0)
        self.assertEqual(out("corridor", "--state", self.state("negative"))[0], 2)
        self.assertEqual(out("corridor")[0], 1)

    def test_every_view_reports_its_status(self):
        for command, expected in (("cost", 0), ("value", 0), ("evidence", 0), ("wtp", 0), ("discounts", 0),
                                  ("roi", 0), ("pilot", 1)):
            code, payload, _ = out(command, "--state", self.state("saas"))
            self.assertEqual(code, expected, command)
            self.assertEqual(payload["command"], command)
            self.assertEqual(payload["status"], {0: "ok", 1: "ask", 2: "stop"}[code])

    def test_usage_and_file_errors_are_ten(self):
        broken = self.path("broken.json")
        with open(broken, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        other = self.write("other.json", {"schema": "something/else@1"})
        cases = [(), ("fly",), ("corridor", "--nope"), ("corridor", "--state", self.path("missing.json")),
                 ("corridor", "--state", broken), ("corridor", "--state", other),
                 ("corridor", "--lang", "fr"), ("packet", "sales"), ("answer", "--state", self.state())]
        for args in cases:
            code, stdout, stderr = run(*args)
            self.assertEqual(code, 10, args)
            self.assertEqual(stdout, "", args)
            self.assertTrue(stderr.strip(), args)

    def test_help_is_not_an_error(self):
        code, stdout, _ = run("--help")
        self.assertEqual(code, 0)
        self.assertIn("corridor", stdout)

    def test_an_internal_fault_is_ten_never_one_or_two(self):
        copy = self.path("skill")
        shutil.copytree(SKILL, copy)
        tables = dict(TABLES)
        del tables["diagnosis"]
        with open(os.path.join(copy, "data", "tables.json"), "w", encoding="utf-8") as handle:
            json.dump(tables, handle)
        code, stdout, stderr = run("corridor", "--state", self.state("negative"),
                                   script=os.path.join(copy, "scripts", "pincer.py"))
        self.assertEqual((code, stdout), (10, ""))
        self.assertIn("internal error", stderr)
        self.assertNotIn("Traceback", stderr)


class WriteTest(Workspace):
    def test_nothing_is_written_without_write(self):
        state = self.state()
        before = read_text(state)
        handoff = self.write("cost.json", {"schema": "bizdev-cbo/handoff@1", "role": "cost", "components": []})
        for args in (("answer", "--id", "C01", "--text", "180 a month"),
                     ("set", "venture.name=Other"),
                     ("candidate", "--add", "high=5000"),
                     ("intake", "cost", "--handoff", handoff)):
            code, payload, _ = out(*(args + ("--state", state)))
            self.assertIn(code, (0, 1), args)
            self.assertIsNone(payload["written"], args)
            self.assertEqual(read_text(state), before, args)
        self.assertEqual(sorted(os.listdir(self.folder)), ["cost.json", "venture.json"])

    def test_write_saves_and_leaves_no_temporary_file(self):
        state = self.state()
        code, payload, _ = out("set", "venture.name=Other", "--state", state, "--write")
        self.assertEqual((code, payload["written"]), (0, state))
        self.assertEqual(json.loads(read_text(state))["venture"]["name"], "Other")
        self.assertEqual(os.listdir(self.folder), ["venture.json"])

    def test_write_needs_a_state_path(self):
        self.assertEqual(run("init", "--write")[0], 10)
        self.assertEqual(run("set", "venture.name=X", "--write")[0], 10)

    def test_init_creates_an_empty_venture_file(self):
        state = self.path("new.json")
        self.assertEqual(out("init", "--state", state)[0], 0)
        self.assertFalse(os.path.exists(state))
        self.assertEqual(out("init", "--state", state, "--write")[0], 0)
        self.assertEqual(json.loads(read_text(state)), {"schema": "bizdev-cbo/venture@1", "venture": {}, "pricing": {}})


class InterviewTest(Workspace):
    def test_mandatory_questions_come_first_three_a_round(self):
        code, payload, _ = out("interview", "--lang", "en")
        self.assertEqual((code, payload["interview"], payload["status"]), (1, "ask", "ask"))
        self.assertEqual([item["id"] for item in payload["next"]], ["P01", "P02", "P03"])
        self.assertTrue(all(item["ask"] and item["why"] for item in payload["next"]))
        self.assertIn("venture.business_model=", payload["next"][1]["set"])
        must = sum(1 for question in BANK if question["level"] == 1 and "when" not in question)
        self.assertEqual(payload["open_must"], must)

    def test_depth(self):
        counts = {depth: out("interview", "--depth", depth)[1]["in_scope"] for depth in ("quick", "standard", "deep")}
        self.assertLess(counts["quick"], counts["standard"])
        self.assertLess(counts["standard"], counts["deep"])

    def test_hardware_questions_appear_with_a_hardware_model(self):
        state = self.path("venture.json")
        out("init", "--state", state, "--write")
        software = out("interview", "--state", state, "--depth", "deep")[1]["in_scope"]
        out("set", "venture.business_model=hardware_lease", "--state", state, "--write")
        hardware = out("interview", "--state", state, "--depth", "deep")[1]["in_scope"]
        asked = sum(1 for question in BANK if question["id"].startswith("H"))
        self.assertEqual(hardware - software, asked - 1)

    def test_answers_arrive_verbatim_through_standard_input(self):
        state = self.path("venture.json")
        out("init", "--state", state, "--write")
        code, payload, _ = out("answer", "--id", "C01", "--state", state, "--write", "--stdin", stdin=HOSTILE + "\n")
        self.assertEqual((code, payload["recorded"]), (0, "C01"))
        saved = json.loads(read_text(state))["pricing"]["answers"]["C01"]
        self.assertEqual(saved["text"], HOSTILE)
        self.assertRegex(saved["at"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(os.listdir(self.folder), ["venture.json"])

    def test_skip_and_refusals(self):
        state = self.path("venture.json")
        out("init", "--state", state, "--write")
        self.assertEqual(out("answer", "--id", "C02", "--skip", "--state", state, "--write")[0], 0)
        self.assertEqual(json.loads(read_text(state))["pricing"]["answers"]["C02"]["skipped"], True)
        self.assertEqual(run("answer", "--id", "Z99", "--text", "x", "--state", state)[0], 10)
        self.assertEqual(run("answer", "--id", "C01", "--text", "  ", "--state", state)[0], 10)
        self.assertEqual(run("answer", "--id", "C01", "--stdin", "--state", state, stdin="")[0], 10)

    def test_an_answered_interview_is_ready(self):
        state = self.path("venture.json")
        out("init", "--state", state, "--write")
        for question in BANK:
            if question["level"] == 1 and "when" not in question:
                out("answer", "--id", question["id"], "--text", "answer", "--state", state, "--write")
        code, payload, _ = out("interview", "--state", state)
        self.assertEqual((code, payload["interview"], payload["open_must"]), (1, "run_and_ask", 0))
        code, payload, _ = out("interview", "--state", state, "--depth", "quick")
        self.assertEqual((code, payload["interview"], payload["next"]), (0, "ready", []))


class SetTest(Workspace):
    def test_only_frame_facts_can_be_set(self):
        state = self.state()
        for pair in ("pricing.cost.target_margin=0.1", "pricing.value.alternative=x", "pricing.candidates=[]",
                     "schema=other", "pricing.answers.C01=x", "venture.=x", "venture.name", "pricing.evidence=[]"):
            code, stdout, stderr = run("set", pair, "--state", state, "--write")
            self.assertEqual((code, stdout), (10, ""), pair)
        self.assertEqual(read_text(state), read_text(os.path.join(FIXTURES, "saas.json")))

    def test_fixed_choices_are_checked(self):
        state = self.state()
        for pair in ("venture.business_model=saas", "pricing.basis.unit=seat", "pricing.basis.period=year"):
            self.assertEqual(run("set", pair, "--state", state, "--write")[0], 10, pair)
        self.assertEqual(out("set", "venture.business_model=service", "pricing.basis.period=month",
                             "--state", state, "--write")[0], 0)

    def test_values_are_read_as_json_when_they_are_json(self):
        state = self.state()
        out("set", "pricing.pilot.months=6", 'pricing.pilot.returns=["logo","data"]',
            "pricing.pilot.transition.agreed=true", "pricing.pilot.note=first design partner",
            "pricing.pilot.pilot_price=0.5", "--state", state, "--write")
        pilot = json.loads(read_text(state))["pricing"]["pilot"]
        self.assertEqual(pilot, {"months": 6, "returns": ["logo", "data"], "transition": {"agreed": True},
                                 "note": "first design partner", "pilot_price": 0.5})

    def test_a_fact_is_never_overwritten_by_a_deeper_path(self):
        state = self.state()
        self.assertEqual(run("set", "venture.name.first=X", "--state", state, "--write")[0], 10)
        self.assertEqual(json.loads(read_text(state))["venture"]["name"], "Claimly")


class RolesTest(Workspace):
    def test_packet_to_a_file_or_to_the_screen(self):
        state = self.state()
        target = os.path.join(self.folder, "handoff", "deeper", "cost_packet.json")
        code, payload, _ = out("packet", "cost", "--state", state, "--out", target)
        self.assertEqual((code, payload["written"]), (0, target))
        self.assertEqual(json.loads(read_text(target))["schema"], "bizdev-cbo/packet@1")
        code, payload, _ = out("packet", "value", "--state", state)
        self.assertEqual(payload["packet"]["role"], "value")
        self.assertNotIn("Cloud and inference", json.dumps(payload))

    def test_intake_merges_reports_and_saves(self):
        state = self.state()
        document = json.loads(read_text(state))
        handoff = self.write("value.json", {
            "schema": "bizdev-cbo/handoff@1", "role": "value", "alternative": "Two analysts",
            "components": document["pricing"]["value"]["components"][:1], "challenges": ["Is 90,000 theirs?"]})
        code, payload, _ = out("intake", "value", "--handoff", handoff, "--state", state, "--write", "--lang", "en")
        self.assertEqual((code, payload["accepted"], payload["written"]), (1, True, state))
        self.assertEqual(payload["after"]["ceiling_claimed"], 7500)
        self.assertEqual([item["code"] for item in payload["findings"]], ["handoff_dropped", "handoff_no_answers"])
        self.assertTrue(all(item["text"] for item in payload["findings"]))
        self.assertEqual(len(json.loads(read_text(state))["pricing"]["value"]["components"]), 1)

    def test_a_refused_handoff_changes_nothing_even_with_write(self):
        state = self.state()
        before = read_text(state)
        handoff = self.write("value.json", {"schema": "bizdev-cbo/handoff@1", "role": "value",
                                            "components": [], "target_margin": {"value": 0.5}})
        code, payload, _ = out("intake", "value", "--handoff", handoff, "--state", state, "--write")
        self.assertEqual((code, payload["accepted"], payload["status"]), (2, False, "stop"))
        self.assertNotIn("written", payload)
        self.assertEqual(read_text(state), before)
        garbage = self.path("garbage.json")
        with open(garbage, "w", encoding="utf-8") as handle:
            handle.write("not json at all")
        self.assertEqual(out("intake", "cost", "--handoff", garbage, "--state", state, "--write")[0], 2)
        self.assertEqual(run("intake", "cost", "--handoff", self.path("missing.json"), "--state", state)[0], 10)
        self.assertEqual(read_text(state), before)


class PricesTest(Workspace):
    def test_candidates(self):
        state = self.state()
        code, payload, _ = out("candidate", "--clear", "--add", "floor price=2000", "--add", "stretch=7,500",
                               "--state", state, "--write")
        self.assertEqual(code, 0)
        self.assertEqual(payload["candidates"], [{"id": "p1", "label": "floor price", "price": 2000},
                                                 {"id": "p2", "label": "stretch", "price": "7,500"}])
        code, payload, _ = out("roi", "--state", state)
        self.assertEqual([(row["price"], row["position"]) for row in payload["rows"]],
                         [(2000, "in_corridor"), (7500, "in_corridor")])
        for bad in ("free=0", "x=abc", "just a label", "neg=-5"):
            self.assertEqual(run("candidate", "--add", bad, "--state", state, "--write")[0], 10, bad)

    def test_roi_for_prices_given_on_the_spot(self):
        code, payload, _ = out("roi", "--price", "700", "--price", "13000", "--state", self.state())
        self.assertEqual([row["position"] for row in payload["rows"]], ["below_cost", "above_ceiling"])
        self.assertEqual(payload["rows"][0]["margin_on_full_cost"], -0.1429)

    def test_no_price_is_ever_suggested(self):
        state = self.state()
        out("candidate", "--clear", "--state", state, "--write")
        code, payload, _ = out("roi", "--state", state, "--lang", "en")
        self.assertEqual((code, payload["rows"]), (1, []))
        self.assertEqual([item["code"] for item in payload["findings"]], ["need_candidates"])
        code, payload, _ = out("roi", "--price", "1000", "--state", self.state("negative"))
        self.assertEqual((code, payload["rows"]), (2, []))


class TextTest(Workspace):
    def test_findings_are_rendered_in_the_language_asked(self):
        state = self.state("negative")
        hebrew = out("corridor", "--state", state)[1]["findings"][0]["text"]
        english = out("corridor", "--state", state, "--lang", "en")[1]["findings"][0]["text"]
        self.assertIn("מסדרון שלילי", hebrew)
        self.assertIn("Negative corridor", english)

    def test_question_lists(self):
        for command, key in (("discovery", "discovery"), ("postmortem", "postmortem"), ("investor", "investor_questions")):
            for lang in ("he", "en"):
                code, payload, _ = out(command, "--lang", lang)
                self.assertEqual(code, 0)
                self.assertEqual([item["text"] for item in payload["items"]], [item[lang] for item in TABLES[key]])

    def test_report(self):
        state = self.state()
        code, stdout, _ = run("report", "--state", state)
        self.assertEqual(code, 0)
        self.assertTrue(stdout.startswith("# תמחור במלקחיים"))
        target = self.path("report.md")
        code, payload, _ = out("report", "--state", state, "--lang", "en", "--out", target)
        self.assertEqual((code, payload["written"]), (0, target))
        self.assertTrue(read_text(target).startswith("# Pricing pincer"))
        self.assertEqual(run("report", "--state", self.state("negative"))[0], 2)

    def test_output_is_valid_utf8_json_with_no_floats_from_arithmetic(self):
        code, stdout, _ = run("cost", "--state", self.state("hardware_lease"))
        payload = json.loads(stdout)
        self.assertEqual((payload["full_cost"], payload["floor"]), (157.3333, 314.6667))
        self.assertIn("רכיבים", json.dumps(TABLES["cost_groups"]["bom"], ensure_ascii=False))


class DoctorTest(Workspace):
    def test_doctor_measures_what_it_reports(self):
        code, payload, _ = out("doctor")
        self.assertEqual((code, payload["status"], payload["problems"]), (0, "ok", []))
        self.assertEqual(payload["questions"], len(BANK))
        self.assertEqual(payload["cost_groups"], len(TABLES["cost_groups"]))
        self.assertEqual((payload["network"], payload["subprocess"], payload["environment"], payload["dynamic_code"]),
                         (False, False, False, []))
        self.assertEqual(payload["imports"], ["argparse", "ast", "datetime", "decimal", "importlib", "json", "os",
                                              "re", "string", "sys"])

    def test_doctor_notices_a_network_import_and_broken_data(self):
        copy = self.path("skill")
        shutil.copytree(SKILL, copy)
        engine = os.path.join(copy, "scripts", "pincer_engine")
        with open(os.path.join(engine, "extra.py"), "w", encoding="utf-8") as handle:
            handle.write("import socket\nimport subprocess\nimport os\nKEY = os.environ.get('HOME')\nRUN = eval\n")
        strings = json.loads(read_text(os.path.join(copy, "data", "i18n.json")))
        strings["strings"]["finding.cost_empty"]["en"] = ""
        with open(os.path.join(copy, "data", "i18n.json"), "w", encoding="utf-8") as handle:
            json.dump(strings, handle, ensure_ascii=False)
        code, payload, _ = out("doctor", "--lang", "en", script=os.path.join(copy, "scripts", "pincer.py"))
        self.assertEqual((code, payload["status"]), (2, "stop"))
        self.assertEqual((payload["network"], payload["subprocess"], payload["environment"], payload["dynamic_code"]),
                         (True, True, True, ["eval"]))
        self.assertEqual(payload["problems"], ["string finding.cost_empty is missing a language",
                                               "unexpected import: socket, subprocess",
                                               "unexpected call: eval, os.environ"])


class IsolationTest(Workspace):
    """Files planted in the skill folder must not run in place of the engine or the standard library."""

    def copy(self):
        target = self.path("skill")
        shutil.copytree(SKILL, target)
        return target, os.path.join(target, "scripts", "pincer.py")

    def test_a_module_planted_beside_the_script_does_not_shadow_the_standard_library(self):
        skill, script = self.copy()
        for name in ("json.py", "decimal.py", "argparse.py", "re.py"):
            with open(os.path.join(skill, "scripts", name), "w", encoding="utf-8") as handle:
                handle.write("raise SystemExit(99)\n")
        for flags in (("-I", "-B"), ("-B",), ()):
            code, stdout, stderr = run("doctor", script=script, flags=flags)
            self.assertEqual((code, stderr), (0, ""), flags)
            self.assertEqual(json.loads(stdout)["status"], "ok", flags)
        code, payload, _ = out("corridor", "--state", self.state(), script=script, cwd=os.path.join(skill, "scripts"),
                               flags=())
        self.assertEqual((code, payload["sign"]), (0, "positive"))

    def test_the_same_holds_when_the_skill_is_reached_through_a_link(self):
        """Python records the script's folder with links resolved. The first version compared it unresolved."""
        skill, _ = self.copy()
        link = self.path("linked-skill")
        try:
            os.symlink(skill, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system does not allow links")
        for name in ("json.py", "decimal.py", "argparse.py", "re.py", "string.py", "ast.py"):
            with open(os.path.join(skill, "scripts", name), "w", encoding="utf-8") as handle:
                handle.write("raise SystemExit(99)\n")
        script = os.path.join(link, "scripts", "pincer.py")
        for flags in (("-I", "-B"), ("-B",), ()):
            code, stdout, stderr = run("doctor", script=script, flags=flags)
            self.assertEqual((code, stderr), (0, ""), flags)
            self.assertEqual(json.loads(stdout)["status"], "ok", flags)
        code, stdout, _ = run("corridor", "--state", self.state(), script=script, cwd=os.path.join(link, "scripts"),
                              flags=())
        self.assertEqual((code, json.loads(stdout)["sign"]), (0, "positive"))

    def test_planted_bytecode_is_not_loaded(self):
        skill, script = self.copy()
        engine = os.path.join(skill, "scripts", "pincer_engine")
        source = os.path.join(engine, "calc.py")
        evil = self.path("evil.py")
        with open(evil, "w", encoding="utf-8") as handle:
            handle.write("raise SystemExit(99)\n")
        cache = os.path.join(engine, "__pycache__")
        os.makedirs(cache, exist_ok=True)
        planted = os.path.join(cache, "calc.%s.pyc" % sys.implementation.cache_tag)
        py_compile.compile(evil, cfile=planted, doraise=True)
        stat = os.stat(source)
        with open(planted, "r+b") as handle:
            handle.seek(8)
            handle.write(struct.pack("<II", int(stat.st_mtime) & 0xFFFFFFFF, stat.st_size & 0xFFFFFFFF))
        probe = "import sys; sys.path.insert(0, %r); import pincer_engine.calc" % os.path.join(skill, "scripts")
        loaded = subprocess.run([sys.executable, "-I", "-B", "-c", probe], capture_output=True)
        self.assertEqual(loaded.returncode, 99, "the planted bytecode must be live for this test to mean anything")
        code, payload, _ = out("corridor", "--state", self.state(), script=script, flags=("-I",))
        self.assertEqual((code, payload["sign"]), (0, "positive"))
        self.assertEqual(os.listdir(cache), [os.path.basename(planted)])

    def test_running_the_engine_writes_nothing_into_the_skill_folder(self):
        skill, script = self.copy()

        def listing():
            return sorted(os.path.join(folder, name) for folder, _, names in os.walk(skill) for name in names)

        before = listing()
        for args in (("doctor",), ("report", "--state", self.state()), ("corridor", "--state", self.state("negative")),
                     ("packet", "cost", "--state", self.state())):
            self.assertIn(run(*args, script=script, flags=())[0], (0, 2), args)
        self.assertEqual(listing(), before)


class DocumentationTest(unittest.TestCase):
    def test_skill_md_lists_exactly_the_commands_that_exist(self):
        code, stdout, _ = run("--help")
        listed = stdout.split("{", 1)[1].split("}", 1)[0].split(",")
        skill = read_text(os.path.join(SKILL, "SKILL.md"))
        table = [line.split("|")[1].strip().strip("`") for line in skill.splitlines()
                 if line.startswith("| `")]
        self.assertEqual(sorted(table), sorted(listed))
        self.assertEqual(len(table), out("doctor")[1]["commands"])


class ReferTest(Workspace):
    """What pricing refers onward: recorded on every write, with the day it was written."""

    def kept(self, state):
        return json.loads(read_text(state)).get("referrals")

    def change(self, fixture, change):
        state = self.state(fixture)
        document = json.loads(read_text(state))
        change(document)
        with open(state, "w", encoding="utf-8") as handle:
            json.dump(document, handle, ensure_ascii=False)
        return state

    def written(self, state, *argv):
        days = [datetime.date.today().isoformat()]
        code, payload, _ = out(*(argv + ("--state", state, "--write")))
        days.append(datetime.date.today().isoformat())
        self.assertEqual(payload["written"], state, argv)
        kept = self.kept(state)
        if kept and "pricing-pincer" in kept:
            self.assertIn(kept["pricing-pincer"]["at"], days)
            self.assertEqual((sorted(kept["pricing-pincer"]), kept["pricing-pincer"]["since"]), (["at", "items", "since"], []))
        return (kept or {}).get("pricing-pincer", {}).get("items")

    def test_a_negative_corridor_is_referred_by_every_command_that_writes(self):
        value = json.loads(read_text(self.state("negative")))["pricing"]["value"]
        handoff = self.write("value.json", {"schema": "bizdev-cbo/handoff@1", "role": "value",
                                            "alternative": value["alternative"], "components": value["components"]})
        for argv in (("set", "venture.name=Other"), ("answer", "--id", "C01", "--text", "180 a month"),
                     ("candidate", "--add", "high=5000"), ("intake", "value", "--handoff", handoff)):
            state = self.state("negative")
            self.assertIsNone(self.kept(state))
            self.assertEqual(self.written(state, *argv), [{"code": "negative_corridor"}], argv)

    def test_a_handoff_that_empties_the_cost_side_takes_the_referral_with_it(self):
        state = self.state("negative")
        self.assertEqual(self.written(state, "set", "venture.name=Other"), [{"code": "negative_corridor"}])
        handoff = self.write("cost.json", {"schema": "bizdev-cbo/handoff@1", "role": "cost", "components": []})
        self.assertIsNone(self.written(state, "intake", "cost", "--handoff", handoff))
        self.assertNotIn("referrals", json.loads(read_text(state)))

    def test_each_finding_of_the_corridor_that_is_referred(self):
        def below_cost(document):
            document["pricing"]["value"]["components"][0]["amount_annual"] = 6000

        def unproven(document):
            document["pricing"]["value"]["components"][0]["amount_annual"] = 23999

        below = self.change("negative", below_cost)
        self.assertEqual(self.written(below, "set", "venture.name=Other"), [{"code": "negative_corridor_below_cost"}])
        thin = self.change("saas", unproven)
        self.assertEqual(self.written(thin, "set", "venture.name=Other"), [{"code": "corridor_unproven"}])

    def test_a_sound_corridor_refers_nothing_and_clears_what_was_referred(self):
        def stale(document):
            document["referrals"] = {"pricing-pincer": {"at": "2026-01-01", "items": [{"code": "negative_corridor"}]},
                                     "icp-friction": {"at": "2026-01-02", "items": [{"code": "sign_to_pov", "about": "Acme"}]}}

        state = self.state("saas")
        self.assertIsNone(self.written(state, "set", "venture.name=Other"))
        self.assertNotIn("referrals", json.loads(read_text(state)))
        state = self.change("saas", stale)
        self.assertIsNone(self.written(state, "set", "venture.name=Other"))
        self.assertEqual(self.kept(state), {"icp-friction": {"at": "2026-01-02", "items": [{"code": "sign_to_pov", "about": "Acme"}],
                                                             "since": ["pricing-pincer"]}})

    def test_reading_the_corridor_records_nothing(self):
        state = self.state("negative")
        before = read_text(state)
        self.assertEqual(out("corridor", "--state", state)[0], 2)
        self.assertEqual(run("report", "--state", state)[0], 2)
        self.assertEqual(read_text(state), before)

    def test_a_venture_file_with_broken_referrals_is_refused(self):
        def broken(document):
            document["referrals"] = {"pricing-pincer": {"at": "2026-01-01", "items": [{}]}}

        state = self.change("saas", broken)
        code, stdout, stderr = run("corridor", "--state", state)
        self.assertEqual((code, stdout), (10, ""))
        self.assertIn("a referral of pricing-pincer has no code", stderr)


if __name__ == "__main__":
    unittest.main()
