"""Twins: skills that also have a repository of their own, carried here as the same folder."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, read_json, read_text
from test_guide import load_tool

build = load_tool("build")
twin = load_tool("twin")
PLUGIN = os.path.join(ROOT, "bizdev-cbo")


class TwinTest(unittest.TestCase):
    def test_the_lock_names_exactly_the_twins(self):
        lock = read_json(os.path.join(ROOT, "tools", "twins.json"))
        self.assertEqual(sorted(lock), sorted(build.TWINS))
        self.assertEqual(sorted(build.TWINS), ["pilot-agreement-traffic-light"])
        self.assertFalse(set(build.TWINS) & set(build.SKILLS))
        for name, row in lock.items():
            self.assertEqual(sorted(row), ["fingerprint", "repository"])
            self.assertEqual(row["repository"], "https://github.com/Nimrod-Zemel/" + name)
            self.assertRegex(row["fingerprint"], r"^[0-9a-f]{64}$")

    def test_every_twin_is_the_folder_its_lock_records(self):
        """A change to a twin that is made here only fails this test. Make it in both places, then run tools/twin.py --lock."""
        self.assertEqual(twin.problems(), [])
        self.assertEqual(twin.main([]), 0)

    def test_a_twin_is_a_whole_skill_with_its_own_engine(self):
        for name, package in build.TWINS.items():
            folder = twin.folder_of(name)
            self.assertTrue(os.path.isfile(os.path.join(folder, "SKILL.md")), name)
            self.assertTrue(os.path.isdir(os.path.join(folder, "scripts", package)), name)
            self.assertFalse(os.path.exists(os.path.join(folder, "scripts", package, "_core")), name)
            self.assertFalse(os.path.exists(os.path.join(folder, "data", "shared.json")), name)
            self.assertIn("name: %s\n" % name, read_text(os.path.join(folder, "SKILL.md")))
            scripts = [leaf for leaf in os.listdir(os.path.join(folder, "scripts")) if leaf.endswith(".py")]
            self.assertEqual(len(scripts), 1, name)
            done = subprocess.run([sys.executable, "-I", "-B", os.path.join(folder, "scripts", scripts[0]), "doctor"], capture_output=True)
            self.assertEqual((done.returncode, json.loads(done.stdout.decode("utf-8"))["status"]), (0, "ok"), name)

    def test_the_super_agent_does_not_route_to_a_twin(self):
        tables = read_text(os.path.join(PLUGIN, "skills", "bizdev-cbo", "data", "tables.json"))
        for name in build.TWINS:
            self.assertNotIn(name, tables)

    def test_every_kind_of_difference_is_named_and_changes_the_fingerprint(self):
        name = "pilot-agreement-traffic-light"
        work = tempfile.mkdtemp(prefix="twin-")
        self.addCleanup(shutil.rmtree, work, True)
        copy = os.path.join(work, name)
        shutil.copytree(twin.folder_of(name), copy, ignore=shutil.ignore_patterns("__pycache__", ".no-bytecode-cache"))
        self.assertEqual(twin.differences(twin.folder_of(name), copy), [])
        self.assertEqual(twin.fingerprint(copy), read_json(twin.LOCK)[name]["fingerprint"])
        self.assertEqual(twin.main(["--against", name, copy]), 0)
        with open(os.path.join(copy, "SKILL.md"), "a", encoding="utf-8") as handle:
            handle.write("one more line\n")
        os.remove(os.path.join(copy, "references", "method.md"))
        with open(os.path.join(copy, "extra.md"), "w", encoding="utf-8") as handle:
            handle.write("x")
        self.assertEqual(twin.differences(twin.folder_of(name), copy),
                         ["only here: references/method.md", "only there: extra.md", "differs: SKILL.md"])
        self.assertNotEqual(twin.fingerprint(copy), read_json(twin.LOCK)[name]["fingerprint"])
        self.assertEqual(twin.main(["--against", name, copy]), 1)

    def test_line_endings_and_caches_do_not_count(self):
        name = "pilot-agreement-traffic-light"
        work = tempfile.mkdtemp(prefix="twin-")
        self.addCleanup(shutil.rmtree, work, True)
        copy = os.path.join(work, name)
        shutil.copytree(twin.folder_of(name), copy, ignore=shutil.ignore_patterns("__pycache__", ".no-bytecode-cache"))
        path = os.path.join(copy, "SKILL.md")
        with open(path, "rb") as handle:
            content = handle.read()
        with open(path, "wb") as handle:
            handle.write(content.replace(b"\n", b"\r\n"))
        os.makedirs(os.path.join(copy, "scripts", "__pycache__"))
        with open(os.path.join(copy, "scripts", "__pycache__", "x.pyc"), "wb") as handle:
            handle.write(b"x")
        self.assertEqual(twin.differences(twin.folder_of(name), copy), [])

    def test_both_readmes_name_the_guest_and_its_repository(self):
        for leaf in ("README.md", "README.he.md"):
            text = read_text(os.path.join(ROOT, leaf))
            for name in build.TWINS:
                self.assertIn("(bizdev-cbo/skills/%s)" % name, text, leaf)
                self.assertIn("(https://github.com/Nimrod-Zemel/%s)" % name, text, leaf)
        self.assertIn("**A guest skill**", read_text(os.path.join(ROOT, "README.md")))


if __name__ == "__main__":
    unittest.main()
