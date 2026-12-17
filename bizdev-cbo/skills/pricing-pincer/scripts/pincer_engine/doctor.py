"""Self-check: the engine inspects its own data and its own source.

What doctor reports about network, subprocess and environment use is measured
by reading the source that is about to run, not declared.
"""

import ast
import os
import string

from ._core import interview
from ._core.text import SEVERITIES, finding

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED_IMPORTS = {"argparse", "ast", "datetime", "decimal", "importlib", "json", "os", "re",
                   "string", "sys"}
NETWORK = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib",
           "xmlrpc", "asyncio", "requests", "webbrowser", "socketserver"}
PROCESS = {"subprocess", "multiprocessing", "ctypes", "pty", "signal", "threading", "concurrent"}
DYNAMIC = {"eval", "exec", "compile", "__import__"}
OS_PROCESS = ("system", "popen", "exec", "spawn", "fork", "kill", "startfile")
OS_ENVIRONMENT = ("environ", "getenv", "putenv", "unsetenv")
LANGS = ("he", "en")
SETTABLE = ("venture.", "pricing.basis.", "pricing.context.", "pricing.pilot.")


def _sources():
    paths = [os.path.join(os.path.dirname(HERE), "pincer.py")]
    for folder, _, names in os.walk(HERE):
        paths.extend(os.path.join(folder, name) for name in sorted(names) if name.endswith(".py"))
    return sorted(paths)


def inspect_sources(paths=None):
    """The modules the engine imports and the risky calls it makes."""
    imports, calls = set(), set()
    for path in paths or _sources():
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    imports.add(node.module.split(".")[0])
            elif isinstance(node, ast.Name) and node.id in DYNAMIC:
                calls.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
                if node.attr.startswith(OS_PROCESS) or node.attr in OS_ENVIRONMENT:
                    calls.add("os." + node.attr)
    imports.discard("pincer_engine")
    return sorted(imports), sorted(calls)


def _fields(text):
    return sorted({name for _, name, _, _ in string.Formatter().parse(text) if name})


def check_data(tables, bank, strings):
    """Problems in the data files, as plain sentences. An empty list means sound."""
    problems = []
    seen = set()
    for question in bank:
        qid = question.get("id", "?")
        if qid in seen:
            problems.append("question %s appears twice" % qid)
        seen.add(qid)
        for key in ("side", "level", "feeds", "he", "en", "why_he", "why_en"):
            if not question.get(key):
                problems.append("question %s has no %s" % (qid, key))
        if question.get("level") not in (1, 2, 3):
            problems.append("question %s has an unknown level" % qid)
        for condition in question.get("when", []):
            if condition.get("op") not in interview.OPERATORS or not condition.get("path"):
                problems.append("question %s has a broken condition" % qid)
        for pair in question.get("set", "").split():
            if not pair.startswith(SETTABLE) or "=" not in pair:
                problems.append("question %s has a set hint outside what can be set" % qid)
    for key, entry in strings.items():
        if any(not entry.get(lang) for lang in LANGS):
            problems.append("string %s is missing a language" % key)
        elif _fields(entry["he"]) != _fields(entry["en"]):
            problems.append("string %s has different placeholders in Hebrew and English" % key)
    for model_id, model in tables["business_models"].items():
        if model.get("track") not in ("software", "hardware") or model.get("unit") not in ("customer", "unit") \
                or model.get("period") not in ("month", "once"):
            problems.append("business model %s is not well formed" % model_id)
    for group_id, group in tables["cost_groups"].items():
        for key in ("he", "en", "tracks", "origin", "prompt_he", "prompt_en"):
            if not group.get(key):
                problems.append("cost group %s has no %s" % (group_id, key))
        if not isinstance(group.get("gross_margin"), bool):
            problems.append("cost group %s does not say whether it is a delivery cost" % group_id)
    for name in ("value_kinds", "source_types", "evidence_types", "pilot_returns"):
        for item_id, item in tables[name].items():
            if any(not item.get(lang) for lang in LANGS):
                problems.append("%s.%s is missing a language" % (name, item_id))
    factors = tables["position_factors"]
    for name, items in (("diagnosis", tables["diagnosis"]), ("discovery", tables["discovery"]),
                        ("postmortem", tables["postmortem"]), ("investor_questions", tables["investor_questions"]),
                        ("position_factors", factors["higher"] + factors["lower"])):
        for item in items:
            if any(not item.get(key) for key in ("id",) + LANGS):
                problems.append("%s has an item without id or text" % name)
    for name in ("metrics", "margin_benchmarks"):
        for item in tables[name]:
            hebrew = sorted(key[:-3] for key in item if key.endswith("_he") and item[key])
            english = sorted(key[:-3] for key in item if key.endswith("_en") and item[key])
            if not item.get("id") or not hebrew or hebrew != english:
                problems.append("%s has an item that is not in both languages" % name)
    for row in tables.get("refers", []):
        if "finding.%s" % row.get("code") not in strings:
            problems.append("the refers table names a finding that has no text: %s" % row.get("code"))
    return problems


def selfcheck(tables, bank, strings):
    imports, calls = inspect_sources()
    problems = check_data(tables, bank, strings)
    unexpected = sorted(set(imports) - ALLOWED_IMPORTS)
    if unexpected:
        problems.append("unexpected import: %s" % ", ".join(unexpected))
    if calls:
        problems.append("unexpected call: %s" % ", ".join(calls))
    return {"imports": imports,
            "network": bool(set(imports) & NETWORK),
            "subprocess": bool(set(imports) & PROCESS) or any(call.startswith("os.") and
                                                               call[3:].startswith(OS_PROCESS) for call in calls),
            "environment": any(call[3:] in OS_ENVIRONMENT for call in calls if call.startswith("os.")),
            "dynamic_code": sorted(call for call in calls if call in DYNAMIC),
            "severities": list(SEVERITIES),
            "problems": problems,
            "findings": [finding("doctor_failed", "stop", detail=problem) for problem in problems]}
