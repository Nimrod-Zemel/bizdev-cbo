"""The repository as a whole: generated files, manifests, documentation and house rules."""

import ast
import json
import os
import re
import unittest

from helpers import FIXTURES, ROOT, SKILL, read_json, read_text, state
from pincer_engine import __version__
from test_guide import load_tool

build = load_tool("build")
PLUGIN = os.path.join(ROOT, "bizdev-cbo")
HEBREW = re.compile("[%s-%s]" % (chr(0x0590), chr(0x05FF)))
DASHES = tuple(chr(code) for code in (0x2013, 0x2014, 0x2015))
TEXT = (".md", ".py", ".json", ".yml", ".yaml", ".txt", ".cfg", ".toml", "")
SKIP_FOLDERS = {".git", "__pycache__", ".no-bytecode-cache"}
AUTHORS_OWN = os.path.join("docs", "guides")


def files(*extensions):
    """Every file in the repository, as paths relative to its root."""
    found = []
    for folder, names, leaves in os.walk(ROOT):
        names[:] = [name for name in names if name not in SKIP_FOLDERS]
        for leaf in leaves:
            path = os.path.relpath(os.path.join(folder, leaf), ROOT)
            if not extensions or os.path.splitext(leaf)[1] in extensions:
                found.append(path)
    return sorted(found)


def frontmatter(text):
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None, text
    pairs = {}
    for line in match.group(1).split("\n"):
        key, separator, value = line.partition(":")
        if separator:
            pairs[key.strip()] = value.strip()
    return pairs, text[match.end():]


def prose(text):
    """A Markdown file without its code blocks."""
    kept, inside = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            inside = not inside
        elif not inside:
            kept.append(line)
    return kept


class GeneratedTest(unittest.TestCase):
    def test_everything_generated_is_fresh(self):
        stale = [os.path.relpath(path, ROOT) for path, content in build.outputs().items()
                 if not os.path.exists(path) or read_text(path) != content]
        self.assertEqual(stale, [], "run python3 tools/build.py")

    def test_the_core_in_the_skill_is_the_core(self):
        source = os.path.join(ROOT, "core", "bizdev_core")
        copy = os.path.join(SKILL, "scripts", "pincer_engine", "_core")
        names = sorted(name for name in os.listdir(source) if name.endswith(".py"))
        self.assertEqual(sorted(name for name in os.listdir(copy) if name.endswith(".py")), names)
        for name in names:
            self.assertEqual(read_text(os.path.join(copy, name)), build.HEADER + read_text(os.path.join(source, name)))

    def test_agents_are_the_role_files(self):
        agents = sorted(os.listdir(os.path.join(PLUGIN, "agents")))
        self.assertEqual(agents, ["pricing-cost.md", "pricing-evidence.md", "pricing-value.md"])
        for name in agents:
            meta, body = frontmatter(read_text(os.path.join(PLUGIN, "agents", name)))
            role = name[len("pricing-"):-len(".md")]
            self.assertEqual(meta["name"], "pricing-" + role)
            self.assertEqual(meta["tools"], "Read, Write", "a role reads a packet and writes a hand-off, nothing more")
            self.assertGreater(len(meta["description"]), 80)
            source = read_text(os.path.join(SKILL, "references", "role-%s.md" % role))
            self.assertTrue(source.endswith(body.lstrip("\n")))
            self.assertIn("PACKET_PATH", body)
            self.assertIn("OUTPUT_PATH", body)
            self.assertIn('"schema": "bizdev-cbo/handoff@1"', body)
            self.assertIn('"role": "%s"' % role, body)

    def test_the_numbers_in_the_readmes_are_the_measured_ones(self):
        stats = read_json(os.path.join(ROOT, "docs", "STATS.json"))
        self.assertEqual(stats, build.stats())
        english = read_text(os.path.join(ROOT, "README.md")).split(build.START)[1].split(build.END)[0]
        for key in ("questions", "mandatory_questions", "hardware_questions", "cost_groups",
                    "hardware_cost_groups", "commands", "tests"):
            self.assertIn(str(stats[key]), re.findall(r"\d+", english), key)
        hebrew = read_text(os.path.join(ROOT, "README.he.md")).split(build.START)[1].split(build.END)[0]
        self.assertEqual(re.findall(r"\d+", hebrew), re.findall(r"\d+", english))
        outside = read_text(os.path.join(ROOT, "README.md")).split(build.START)[0]
        self.assertIsNone(re.search(r"\b\d+ (tests|questions|commands)\b", outside), "a number typed by hand")


class SkillTest(unittest.TestCase):
    def setUp(self):
        self.text = read_text(os.path.join(SKILL, "SKILL.md"))
        self.meta, self.body = frontmatter(self.text)

    def test_frontmatter(self):
        self.assertEqual(sorted(self.meta), ["description", "name"])
        self.assertEqual(self.meta["name"], os.path.basename(SKILL))
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        description = self.meta["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertNotIn("<", description)
        for must in ("Use when", "Do NOT use", "never picks the price", "negative corridor"):
            self.assertIn(must, description)

    def test_it_stays_short(self):
        self.assertLessEqual(len(self.text.splitlines()), 300)

    def test_every_file_it_points_at_exists(self):
        for path in re.findall(r"`((?:references|data|scripts)/[^`\s]+)`", self.text):
            self.assertTrue(os.path.exists(os.path.join(SKILL, path)), path)
        self.assertEqual(sorted(os.listdir(os.path.join(SKILL, "references"))),
                         ["method.md", "role-cost.md", "role-evidence.md", "role-value.md"])

    def test_the_decisions_are_in_the_rules(self):
        for rule in ("Interview first", "Never state a number from your head", "Never pick the price",
                     "No capture rule and no numeric range", "No ready-made sheet", "The founder's lens",
                     "A negative corridor stops the skill", "Guidelines, not legal drafting",
                     "The report is internal", "Say what was not checked", "Proof of Value, not POC"):
            self.assertIn(rule, self.body)

    def test_examples_in_the_skill_run(self):
        """Every command line shown in SKILL.md names a real command with real options."""
        from pincer_engine import cli
        parser = cli.build_parser()
        shown = re.findall(r"pincer\.py ([a-z]+)((?: [^\n`<]*)?)", self.text)
        self.assertGreaterEqual(len(shown), 3)
        for command, _ in shown:
            self.assertIn(command, parser.command_names + ["<command>"])
        source = read_text(os.path.join(SKILL, "scripts", "pincer_engine", "cli.py"))
        flags = set(re.findall(r"(?<![-\w])(--[a-z][a-z-]*)", self.body))
        self.assertGreaterEqual(len(flags), 8)
        for flag in flags:
            self.assertTrue('"%s"' % flag in source, "SKILL.md shows an option the engine does not have: " + flag)

    def test_references_do_not_contradict_the_decisions(self):
        method = read_text(os.path.join(SKILL, "references", "method.md"))
        self.assertIn("there is no rule for the share of value to capture and no numeric range", method)
        self.assertIn("there is no ready-made sheet", method)
        for role in ("cost", "value", "evidence"):
            text = read_text(os.path.join(SKILL, "references", "role-%s.md" % role))
            self.assertIn("nothing else", text)
        self.assertIn("never discusses a price", read_text(os.path.join(SKILL, "references", "role-cost.md")))
        self.assertIn("never discusses a price", read_text(os.path.join(SKILL, "references", "role-value.md")))
        self.assertIn("It never picks the price", read_text(os.path.join(SKILL, "references", "role-evidence.md")))


class ManifestTest(unittest.TestCase):
    def test_versions_agree(self):
        plugin = read_json(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"))
        market = read_json(os.path.join(ROOT, ".claude-plugin", "marketplace.json"))
        first = re.search(r"^## (\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})\)", read_text(os.path.join(ROOT, "CHANGELOG.md")), re.M)
        self.assertEqual({plugin["version"], market["metadata"]["version"], first.group(1)}, {__version__})
        self.assertTrue(state.is_date(first.group(2)))

    def test_manifests(self):
        plugin = read_json(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"))
        market = read_json(os.path.join(ROOT, ".claude-plugin", "marketplace.json"))
        self.assertEqual((plugin["name"], plugin["license"]), ("bizdev-cbo", "Apache-2.0"))
        self.assertEqual(plugin["author"]["name"], "Nimrod Zemel")
        self.assertEqual([entry["name"] for entry in market["plugins"]], ["bizdev-cbo"])
        self.assertTrue(os.path.isdir(os.path.join(ROOT, market["plugins"][0]["source"])))
        for name in sorted(os.listdir(os.path.join(PLUGIN, "skills"))):
            self.assertTrue(os.path.isfile(os.path.join(PLUGIN, "skills", name, "SKILL.md")), name)
        self.assertEqual(sorted(os.listdir(os.path.join(PLUGIN, "skills"))), sorted(build.SKILLS))


class HouseRulesTest(unittest.TestCase):
    def test_no_dashes_in_anything_written_here(self):
        for path in files(*TEXT):
            if path.startswith(AUTHORS_OWN) or path == "LICENSE":
                continue
            text = read_text(os.path.join(ROOT, path))
            for dash in DASHES:
                self.assertNotIn(dash, text, path)

    def test_hebrew_documents_open_every_line_and_cell_with_hebrew(self):
        documents = [path for path in files(".md") if path.endswith(".he.md") and not path.startswith(AUTHORS_OWN)]
        self.assertGreaterEqual(len(documents), 3)
        for path in documents:
            for line in prose(read_text(os.path.join(ROOT, path))):
                if line.startswith("<!--"):
                    continue
                cells = line.strip().strip("|").split("|") if line.lstrip().startswith("|") else [line]
                for cell in cells:
                    letters = [char for char in re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell) if char.isalpha()]
                    if letters:
                        self.assertTrue(HEBREW.match(letters[0]), "%s: %s" % (path, cell.strip()[:60]))

    def test_english_documents_hold_no_stray_hebrew(self):
        allowed = {"README.md": 2, "ROADMAP.md": 1}
        for path in files(".md"):
            if path.endswith(".he.md") or path.startswith(AUTHORS_OWN) or path.startswith("evals"):
                continue
            lines = [line for line in prose(read_text(os.path.join(ROOT, path))) if HEBREW.search(line)]
            self.assertLessEqual(len(lines), allowed.get(os.path.basename(path), 0), "%s: %s" % (path, lines[:1]))

    def test_no_invisible_characters_in_anything_written_here(self):
        """Direction marks and zero-width characters can hide what a line of code does."""
        hidden = [chr(code) for code in list(range(0x200B, 0x2010)) + list(range(0x202A, 0x202F))
                  + list(range(0x2066, 0x206A)) + [0xFEFF, 0x00AD]]
        for path in files(*TEXT):
            if path.startswith(AUTHORS_OWN):
                continue
            text = read_text(os.path.join(ROOT, path))
            for char in hidden:
                self.assertNotIn(char, text, "%s holds U+%04X" % (path, ord(char)))

    def test_nothing_private_or_local_is_in_the_repository(self):
        patterns = (r"@gmail\.com", r"/home/claude", r"/root/", r"/Users/", r"claude\.ai/code", r"session_[0-9A-Za-z]{8,}",
                    r"Co-Authored-By", r"ghp_[0-9A-Za-z]{20,}", r"sk-ant-", r"BEGIN [A-Z ]*PRIVATE KEY")
        for path in files(*TEXT):
            if path == os.path.join("tests", "test_repo.py"):
                continue
            text = read_text(os.path.join(ROOT, path))
            for pattern in patterns:
                self.assertIsNone(re.search(pattern, text), "%s matches %s" % (path, pattern))

    def test_no_stray_files(self):
        for path in files():
            self.assertFalse(path.endswith((".pyc", ".tmp", ".DS_Store")), path)
            self.assertNotIn(os.path.basename(path), ("venture.json", "report.md"), path)
        root = sorted(name for name in os.listdir(ROOT) if name not in SKIP_FOLDERS)
        self.assertEqual(root, sorted([".claude-plugin", ".github", ".gitattributes", ".gitignore", "ACKNOWLEDGEMENTS.md", "CHANGELOG.md",
                                       "LICENSE", "README.he.md", "README.md", "ROADMAP.md", "SECURITY.md",
                                       "THIRD_PARTY_NOTICES.md", "bizdev-cbo", "core", "docs", "evals", "tests", "tools"]))

    def test_example_ventures_are_valid_and_invented(self):
        names = sorted(os.listdir(FIXTURES))
        self.assertEqual(names, ["hardware_lease.json", "negative.json", "saas.json"])
        for name in names:
            data = state.load(os.path.join(FIXTURES, name))
            self.assertIn(data["venture"]["name"], ("Claimly", "SenseGrid", "Thinly"))

    def test_the_gitignore_keeps_a_founders_files_out(self):
        ignored = read_text(os.path.join(ROOT, ".gitignore")).split("\n")
        for line in ("/venture.json", "/handoff/", "__pycache__/", "*.tmp"):
            self.assertIn(line, ignored)


class DocumentationTest(unittest.TestCase):
    def test_every_relative_link_leads_somewhere(self):
        for path in files(".md"):
            if path.startswith(AUTHORS_OWN + os.sep + "pricing"):
                continue
            folder = os.path.dirname(os.path.join(ROOT, path))
            for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", "\n".join(prose(read_text(os.path.join(ROOT, path))))):
                if not target.startswith(("http://", "https://", "mailto:")):
                    self.assertTrue(os.path.exists(os.path.join(folder, target)), "%s -> %s" % (path, target))

    def test_every_path_the_readme_lays_out_exists(self):
        for name in ("README.md", "README.he.md"):
            text = read_text(os.path.join(ROOT, name))
            rows = [line for line in text.split("\n") if line.startswith("| ") and "`" in line.split("|")[1]]
            self.assertEqual(len(rows), 7, name)
            for row in rows:
                path = re.search(r"`([^`]+)`", row).group(1)
                self.assertTrue(os.path.isdir(os.path.join(ROOT, path)), path)
            for command in re.findall(r"^python3 (\S+\.py)", text, re.M):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, command)), command)
            for fixture in re.findall(r"--state (\S+)", text):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, fixture)), fixture)

    def test_what_the_readme_says_ci_runs_is_what_ci_runs(self):
        workflow = read_text(os.path.join(ROOT, ".github", "workflows", "ci.yml"))
        jobs = re.findall(r'- \{os: ([a-z]+)-[a-z0-9.]+, python: "([0-9.]+)"\}', workflow)
        self.assertEqual(sorted(jobs), [("macos", "3.13"), ("macos", "3.9"), ("ubuntu", "3.13"), ("ubuntu", "3.9")])
        self.assertIn("on Linux and on macOS, with Python 3.9 and with Python 3.13", read_text(os.path.join(ROOT, "README.md")))
        for step in ("tools/build.py --check", "tools/guide.py --check", "unittest discover -s tests -t tests",
                     "pincer.py doctor", "tools/mutate.py"):
            self.assertIn(step, workflow)

    def test_actions_are_pinned_to_a_commit(self):
        workflow = read_text(os.path.join(ROOT, ".github", "workflows", "ci.yml"))
        uses = re.findall(r"uses: (\S+)", workflow)
        self.assertEqual(len(uses), 4)
        for action in uses:
            self.assertRegex(action, r"^actions/[a-z-]+@[0-9a-f]{40}$")
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertIn("persist-credentials: false", workflow)

    def test_the_readme_does_not_claim_what_was_not_run(self):
        text = read_text(os.path.join(ROOT, "README.md"))
        not_checked = text.split("Not checked:")[1].split("## Layout")[0]
        for item in ("A full run with a model", "Installing the plugin", "Founders reading", "not run", "Windows"):
            self.assertIn(item, not_checked)
        self.assertEqual(read_json(os.path.join(ROOT, "evals", "pricing-pincer.json"))["status"], "written, not run")

    def test_the_two_readmes_have_the_same_shape(self):
        english = read_text(os.path.join(ROOT, "README.md")).split("\n")
        hebrew = read_text(os.path.join(ROOT, "README.he.md")).split("\n")
        shape = lambda lines: [re.match(r"^(#+|- |\| |```|\d+\. )?", line).group(0) for line in lines if line.strip()]
        self.assertEqual(shape(hebrew), shape(english))


class MutationToolTest(unittest.TestCase):
    """The mutation run itself is slow and runs in CI. Here: the tool makes the mutants it claims to."""

    @classmethod
    def setUpClass(cls):
        cls.mutate = load_tool("mutate")
        cls.made = {path: cls.mutate.mutants(path) for path in cls.mutate.TARGETS}

    def test_it_changes_one_thing_at_a_time_and_puts_it_back(self):
        import difflib
        path = self.mutate.TARGETS[0]
        original = ast.unparse(ast.parse(read_text(os.path.join(ROOT, path)))) + "\n"
        made = self.made[path]
        self.assertEqual(self.mutate.mutants(path), made, "making mutants must leave nothing behind")
        self.assertGreater(len(made), 300)
        self.assertEqual(len({key for key, _, _ in made}), len(made), "every mutant has its own name")
        for key, line, source in made[::25]:
            ast.parse(source)
            changed = [row for row in difflib.unified_diff(original.split("\n"), source.split("\n"), lineterm="", n=0)
                       if row[:1] in "+-" and row[:3] not in ("+++", "---")]
            self.assertEqual(len(changed), 2, key)

    def test_every_kind_of_change_is_made(self):
        keys = [key for mutants in self.made.values() for key, _, _ in mutants]
        for ending in ("-> LtE", "-> Lt", "-> GtE", "-> NotEq", "-> IsNot", "-> NotIn", "-> Sub", "-> Mult",
                       "-> Div", "-> And", "-> Or", "-> drop not", "-> ONE", "-> ZERO", "-> True", "-> False",
                       "-> 'ask'", "-> 'note'"):
            self.assertTrue(any(key.split(" #")[0].endswith(ending) for key in keys), ending)

    def test_accepted_mutants_exist_and_carry_a_reason(self):
        accepted = read_json(os.path.join(ROOT, "tools", "mutants_accepted.json"))
        keys = {key for mutants in self.made.values() for key, _, _ in mutants}
        self.assertLessEqual(len(accepted), 5, "an accepted mutant is an exception, not a habit")
        for key, reason in accepted.items():
            self.assertIn(key, keys)
            self.assertGreater(len(reason), 30, key)


class LicenceTest(unittest.TestCase):
    def test_licence(self):
        text = read_text(os.path.join(ROOT, "LICENSE"))
        self.assertIn("Apache License\n                           Version 2.0, January 2004", text)
        self.assertIn("END OF TERMS AND CONDITIONS", text)
        self.assertIn("Copyright 2026 Nimrod Zemel", text)
        self.assertEqual(len(text.splitlines()), 202)

    def test_no_third_party_code_and_the_notice_says_so(self):
        notice = read_text(os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"))
        self.assertIn("No third-party code is distributed in this repository.", notice)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "licenses")))
        markers = re.compile(r"(adapted from|copied from|derived from|vendored from|SPDX-License-Identifier|\(c\) 20|©)", re.I)
        for path in files(".py"):
            if path == os.path.join("tests", "test_repo.py"):
                continue
            self.assertIsNone(markers.search(read_text(os.path.join(ROOT, path))), path)

    def test_only_the_standard_library_is_imported(self):
        import sys
        standard = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        local = {"helpers", "pincer_engine", "test_guide", "bizdev_core"}
        for path in files(".py"):
            for node in ast.walk(ast.parse(read_text(os.path.join(ROOT, path)))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    if standard is not None and name not in local:
                        self.assertIn(name, standard, "%s imports %s" % (path, name))

    def test_the_guides_are_marked_as_not_open_source(self):
        text = read_text(os.path.join(ROOT, "docs", "guides", "README.md"))
        self.assertIn("All rights reserved", text)
        self.assertIn("does not cover anything in this folder", text)
        self.assertIn("all rights reserved", read_text(os.path.join(ROOT, "README.md")))

    def test_acknowledgements_name_only_what_can_be_checked(self):
        text = read_text(os.path.join(ROOT, "ACKNOWLEDGEMENTS.md"))
        self.assertEqual(re.findall(r"https?://\S+?(?=[)\s])", text), ["https://github.com/lool-ventures/founder-skills"])
        self.assertEqual(len([line for line in text.split("\n") if line.startswith("- ")]), 2)


if __name__ == "__main__":
    unittest.main()
