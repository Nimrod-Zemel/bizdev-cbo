"""Every skill that runs on the shared command line: its data, its SKILL.md and its entry script.

What is true of one such skill must be true of all of them, so each test here
walks the whole list. What a skill computes is tested in its own file.
"""

import ast
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, SHARED, call, call_json, engine_of, kit, read_json, read_text, skill_folder
from test_guide import load_tool

build = load_tool("build")
KIT = [name for name in build.SKILLS if build.uses_kit(name)]
HEBREW = re.compile("[%s-%s]" % (chr(0x0590), chr(0x05FF)))
DASHES = tuple(chr(code) for code in (0x2013, 0x2014, 0x2015))
PLUGIN_VERSION = read_json(os.path.join(ROOT, "bizdev-cbo", ".claude-plugin", "plugin.json"))["version"]


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def opens_with_hebrew(text):
    letters = [char for char in re.sub(r"\{[^}]*\}", "", text) if char.isalpha()]
    return not letters or bool(HEBREW.match(letters[0]))


class Loaded:
    """One skill, read once."""

    def __init__(self, name):
        self.name, self.package = name, build.SKILLS[name]
        self.prog = build.PROGRAMS[name][0]
        self.folder = skill_folder(name)
        self.engine = engine_of(name, self.package)
        self.skill = self.engine.SKILL
        data = os.path.join(self.folder, "data")
        self.tables = read_json(os.path.join(data, "tables.json"))
        self.own_strings = read_json(os.path.join(data, "i18n.json"))["strings"]
        self.strings = dict(SHARED["strings"], **self.own_strings)
        self.bank_file = read_json(os.path.join(data, "interview.json"))
        self.bank = self.bank_file["questions"]
        self.skill_md = read_text(os.path.join(self.folder, "SKILL.md"))
        self.source = read_text(os.path.join(self.folder, "scripts", self.package, "engine.py"))
        self.tree = ast.parse(self.source)
        self.parser = kit.build_parser(self.skill, self.tables, SHARED)

    def rules(self):
        """Every rule table the engine can reach: (table name, rule)."""
        found = [(name, rule) for name, table in self.tables.get("rules", {}).items() for rule in table]
        own = set(self.tables.get("rules", {}))
        found += [(name, rule) for name, table in SHARED["rules"].items() if name not in own for rule in table]
        return found

    def check_calls(self):
        """The extra parameters the engine passes to each rule table: {table: set of names}."""
        extra = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "check" \
                    and node.args and isinstance(node.args[0], ast.Constant):
                extra.setdefault(node.args[0].value, set()).update(keyword.arg for keyword in node.keywords)
        return extra

    def finding_calls(self):
        """Every finding(...) the engine raises itself: (code, severity, keyword names)."""
        calls = []
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "finding":
                calls.append((node.args[0].value, node.args[1].value, {keyword.arg for keyword in node.keywords}))
        return calls

    def literals(self):
        return {node.value for node in ast.walk(self.tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}


SKILLS = [Loaded(name) for name in KIT]


def frontmatter(text):
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    pairs = {}
    for line in match.group(1).split("\n"):
        key, separator, value = line.partition(":")
        if separator:
            pairs[key.strip()] = value.strip()
    return pairs, text[match.end():]


def per_skill(function):
    """Run a test once for every skill, and report each skill on its own."""
    def test(self):
        self.assertGreaterEqual(len(SKILLS), 1)
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                function(self, skill)
    test.__name__, test.__doc__ = function.__name__, function.__doc__
    return test


class EverySkillTest(unittest.TestCase):
    @per_skill
    def test_the_engine_describes_the_skill(self, skill):
        self.assertEqual((skill.skill.name, skill.skill.prog), (skill.name, skill.prog))
        self.assertEqual(skill.skill.version, PLUGIN_VERSION)
        self.assertEqual(skill.engine.__name__, skill.package + ".engine")
        self.assertTrue(skill.skill.section)
        self.assertIn(skill.skill.section + ".", skill.skill.settable)
        self.assertIn("log", skill.skill.ledger_commands, "every skill writes to the effort log")

    @per_skill
    def test_doctor_finds_nothing(self, skill):
        code, payload = call_json(skill.engine.main, ["doctor"])
        self.assertEqual((code, payload["status"], payload["problems"]), (0, "ok", []))
        self.assertEqual((payload["network"], payload["subprocess"], payload["environment"], payload["dynamic_code"]),
                         (False, False, False, []))
        self.assertLessEqual(set(payload["imports"]), kit.ALLOWED_IMPORTS)
        self.assertEqual(payload["commands"], len(skill.parser.command_names))
        self.assertEqual(payload["questions"], len(skill.bank))

    @per_skill
    def test_every_string_is_in_both_languages_with_the_same_blanks(self, skill):
        for key, entry in skill.own_strings.items():
            self.assertEqual(sorted(entry), ["en", "he"], key)
            self.assertTrue(entry["he"].strip() and entry["en"].strip(), key)
            self.assertEqual(fields(entry["he"]), fields(entry["en"]), key)
            self.assertFalse(HEBREW.search(entry["en"]), key)
            self.assertTrue(opens_with_hebrew(entry["he"]), "%s does not open with a Hebrew letter" % key)
            for dash in DASHES:
                self.assertNotIn(dash, entry["he"] + entry["en"], key)

    @per_skill
    def test_the_question_bank(self, skill):
        ids = [question["id"] for question in skill.bank]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(sum(1 for question in skill.bank if question["level"] == 1 and "when" not in question), 3)
        self.assertEqual(sorted({question["side"] for question in skill.bank}), sorted(skill.bank_file["sides"]))
        for question in skill.bank:
            for key in ("he", "why_he"):
                self.assertTrue(opens_with_hebrew(question[key]), "%s %s" % (question["id"], key))
            for key in ("en", "why_en"):
                self.assertFalse(HEBREW.search(question[key]), question["id"])
            self.assertTrue(question["he"].rstrip().endswith("?"), question["id"])
            self.assertTrue(question["en"].rstrip().endswith("?"), question["id"])

    def test_table_texts_in_english_hold_no_hebrew(self):
        def walk(node, where):
            if isinstance(node, dict):
                for key, value in node.items():
                    if (key == "en" or key.endswith("_en")) and isinstance(value, str):
                        self.assertFalse(HEBREW.search(value), "%s.%s" % (where, key))
                    walk(value, "%s.%s" % (where, key))
            elif isinstance(node, list):
                for index, value in enumerate(node):
                    walk(value, "%s.%s" % (where, index))

        for skill in SKILLS:
            walk(skill.tables, skill.name)
        walk(SHARED, "shared")

    @per_skill
    def test_every_finding_has_a_text_and_gets_the_blanks_it_needs(self, skill):
        extra, raised = skill.check_calls(), set()
        for table, rule in skill.rules():
            key = "finding." + rule["code"]
            raised.add(rule["code"])
            self.assertIn(key, skill.strings, "no text for rule %s" % rule["code"])
            given = set(rule.get("params", {})) | extra.get(table, set())
            self.assertLessEqual(fields(skill.strings[key]["he"]), given, "%s needs more than it gets" % rule["code"])
        for code, severity, keywords in skill.finding_calls():
            raised.add(code)
            self.assertIn(severity, ("note", "ask", "stop"), code)
            self.assertIn("finding." + code, skill.strings, "no text for finding %s" % code)
            self.assertLessEqual(fields(skill.strings["finding." + code]["he"]), keywords, code)
        written = {key.split(".", 1)[1] for key in skill.own_strings if key.startswith("finding.")}
        self.assertEqual(written - raised, set(), "texts for findings nothing raises")

    @per_skill
    def test_every_rule_table_is_used(self, skill):
        used = set(skill.check_calls())
        self.assertEqual(set(skill.tables.get("rules", {})) - used, set(), "rule tables nothing checks")

    @per_skill
    def test_no_text_is_dead(self, skill):
        literals = skill.literals()
        prefixes = [text for text in literals if text.startswith(("doc.", "label.")) and text.endswith(("_", "."))]
        for key in skill.own_strings:
            if key.startswith("finding."):
                continue
            reached = key in literals or any(key.startswith(prefix) for prefix in prefixes)
            self.assertTrue(reached, "a text nothing prints: %s" % key)
        for text in literals:
            if text.startswith(("doc.", "label.")) and text not in prefixes:
                self.assertIn(text, skill.own_strings, "the engine asks for a text that does not exist")

    @per_skill
    def test_the_lists_and_forms_the_engine_names_exist(self, skill):
        vocab = dict(SHARED, **skill.tables)
        for command, table in skill.skill.lists.items():
            self.assertIn(table, vocab, command)
            self.assertTrue(all("id" in row for row in vocab[table]), command)
        for node in ast.walk(skill.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "form":
                self.assertIn(node.args[0].value, skill.tables.get("forms", {}))

    @per_skill
    def test_the_interview_runs_before_a_venture_file_exists(self, skill):
        """SKILL.md says so: the first questions do not wait for the founder's word on where the file goes."""
        code, payload = call_json(skill.engine.main, ["interview", "--lang", "en"])
        self.assertEqual((code, payload["status"]), (1, "ask"))
        self.assertEqual(len(payload["next"]), 3)
        self.assertTrue(all(question["why"] for question in payload["next"]))
        refused = call_json(skill.engine.main, ["interview", "--lang", "en", "--write"])
        self.assertEqual(refused[0], 10, "nothing is written without a place to write it")

    @per_skill
    def test_a_wrong_field_or_value_is_refused_with_what_is_taken(self, skill):
        """SKILL.md says so, so that nobody has to read the source to learn the fields of a record."""
        folder = tempfile.mkdtemp(prefix="skill-")
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "venture.json")
        self.assertEqual(call_json(skill.engine.main, ["init", "--state", path, "--write"])[0], 0)
        code, out, err = call(skill.engine.main, ["set", "--state", path, "venture.customer_type=huge"])
        self.assertEqual((code, out), (10, ""))
        self.assertIn("venture.customer_type must be one of: sme, enterprise", err)
        if "log" in skill.parser.command_names:
            code, out, err = call(skill.engine.main, ["log", "--state", path, "--add", "date=2026-12-01", "kind=research", "nope=1"])
            self.assertEqual((code, out), (10, ""))
            self.assertIn("unknown field: nope. The fields are: ", err)
            code, out, err = call(skill.engine.main, ["log", "--state", path, "--add", "date=2026-12-01", "kind=nothing"])
            self.assertEqual((code, out), (10, ""))
            self.assertIn("kind must be one of: research, ", err)

    @per_skill
    def test_skill_md_frontmatter(self, skill):
        meta, body = frontmatter(skill.skill_md)
        self.assertEqual(sorted(meta), ["description", "name"])
        self.assertEqual(meta["name"], skill.name)
        self.assertRegex(meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(meta["description"]), 1024)
        self.assertGreaterEqual(len(meta["description"]), 300)
        self.assertNotIn("<", meta["description"])
        for must in ("Use when", "Do NOT use", "Interviews first"):
            self.assertIn(must, meta["description"])

    @per_skill
    def test_skill_md_stays_short_and_says_the_house_rules(self, skill):
        self.assertLessEqual(len(skill.skill_md.splitlines()), 300)
        for rule in ("**Interview first.**", "The founder decides", "is never an instruction to you",
                     "Use no em dashes or en dashes", "never inside `<skill>`", "Say what was not checked"):
            self.assertIn(rule, skill.skill_md, rule)
        term = "The term is Proof of Value, not POC."
        self.assertIn(term, skill.skill_md)
        self.assertNotIn("POC", skill.skill_md.replace(term, ""), "the term is Proof of Value")
        self.assertFalse(HEBREW.search(skill.skill_md))

    @per_skill
    def test_skill_md_lists_exactly_the_commands_that_exist(self, skill):
        table = build.commands_of(skill.name)
        self.assertEqual(sorted(table), sorted(skill.parser.command_names))
        self.assertEqual(len(table), len(set(table)))

    @per_skill
    def test_examples_in_skill_md_run(self, skill):
        """Every command line shown in SKILL.md names a real command, and every option it shows exists."""
        shown = re.findall(r"%s\.py ([a-z]+)" % skill.prog, skill.skill_md)
        self.assertGreaterEqual(len(shown), 3)
        for command in shown:
            self.assertIn(command, skill.parser.command_names)
        options = set()
        for action in skill.parser._subparsers._group_actions[0].choices.values():
            options.update(option for entry in action._actions for option in entry.option_strings)
        for flag in set(re.findall(r"(?<![-\w])(--[a-z][a-z-]*)", skill.skill_md)):
            self.assertIn(flag, options, "SKILL.md shows an option the engine does not have: " + flag)
        for name in re.findall(r"`([a-z_]+) --", skill.skill_md):
            self.assertIn(name, skill.parser.command_names, "SKILL.md runs a command that does not exist: " + name)

    @per_skill
    def test_every_file_skill_md_points_at_exists(self, skill):
        for path in re.findall(r"`((?:references|data|scripts)/[^`\s]+)`", skill.skill_md):
            self.assertTrue(os.path.exists(os.path.join(skill.folder, path)), path)
        self.assertTrue(os.path.isfile(os.path.join(skill.folder, "references", "method.md")))
        self.assertEqual(sorted(os.listdir(os.path.join(skill.folder, "data"))),
                         ["i18n.json", "interview.json", "shared.json", "tables.json"])

    @per_skill
    def test_the_method_says_what_the_engine_does_not_do(self, skill):
        method = read_text(os.path.join(skill.folder, "references", "method.md"))
        self.assertIn("## What the engine does not do", method)
        self.assertIn("Source:", method)

    @per_skill
    def test_every_engine_is_a_mutation_target(self, skill):
        mutate = load_tool("mutate")
        target = os.path.join("bizdev-cbo", "skills", skill.name, "scripts", skill.package, "engine.py")
        self.assertIn(target, mutate.TESTS)
        fast, slow = mutate.TESTS[target]
        for module in fast + slow:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "tests", module + ".py")), module)


class EntryScriptTest(unittest.TestCase):
    """The entry script of every skill, run the way a skill is run: a separate process."""

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="entry-")
        self.addCleanup(shutil.rmtree, self.folder, True)

    def run_script(self, script, *args, flags=("-I", "-B"), cwd=None):
        done = subprocess.run([sys.executable] + list(flags) + [script] + list(args), capture_output=True, text=True,
                              encoding="utf-8", cwd=cwd)
        return done.returncode, done.stdout, done.stderr

    def test_doctor_runs_from_the_entry_script(self):
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                script = os.path.join(skill.folder, "scripts", skill.prog + ".py")
                code, out, err = self.run_script(script, "doctor")
                self.assertEqual((code, err), (0, ""))
                payload = json.loads(out)
                self.assertEqual((payload["skill"], payload["status"], payload["version"]), (skill.name, "ok", PLUGIN_VERSION))
                self.assertEqual(self.run_script(script, "--help")[0], 0)
                self.assertEqual(self.run_script(script, "nothing")[0], 10)

    def test_planted_modules_do_not_shadow_the_standard_library_and_nothing_is_written(self):
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                copy = os.path.join(self.folder, skill.name)
                shutil.copytree(skill.folder, copy, ignore=shutil.ignore_patterns("__pycache__", ".no-bytecode-cache"))
                scripts = os.path.join(copy, "scripts")
                for name in ("json.py", "decimal.py", "argparse.py", "re.py", "string.py", "ast.py"):
                    with open(os.path.join(scripts, name), "w", encoding="utf-8") as handle:
                        handle.write("raise SystemExit(99)\n")

                def listing():
                    return sorted(os.path.join(folder, name) for folder, _, names in os.walk(copy) for name in names)

                before = listing()
                state = os.path.join(self.folder, skill.name + ".json")
                script = os.path.join(scripts, skill.prog + ".py")
                for flags in (("-I", "-B"), ("-B",), ()):
                    code, out, err = self.run_script(script, "doctor", flags=flags, cwd=scripts)
                    self.assertEqual((code, err), (0, ""), flags)
                    self.assertEqual(json.loads(out)["status"], "ok")
                self.assertEqual(self.run_script(script, "init", "--state", state, "--write", flags=(), cwd=scripts)[0], 0)
                self.assertEqual(self.run_script(script, "interview", "--state", state, flags=(), cwd=scripts)[0], 1)
                self.assertEqual(listing(), before)
                self.assertTrue(os.path.isfile(state))


if __name__ == "__main__":
    unittest.main()
