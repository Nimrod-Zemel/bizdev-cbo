"""The shared command line of a bizdev-cbo skill.

A skill describes itself: its name, its section in the venture file, the
tables it lists and the commands it adds. What the skills have in common is
written once, here: creating the venture file, the interview, setting facts,
leads and the effort log, records described by a table, documents, output,
exit codes and the self-check. After every command that changes the venture
file, what the skill refers on to another skill is recorded again.

Exit codes: 0 ok, 1 questions for the founder, 2 stop, 10 usage or internal error.
A file is written only with --write (the venture file) or --out (a document).
"""

import argparse
import ast
import json
import os
import string
import sys
from decimal import Decimal

from . import interview, ledger, referrals, rules, state as st
from .money import out
from .text import EXIT_ERROR, SEVERITIES, Strings, exit_code, finding, status_of

LANGS = ("he", "en")
LEDGER = ("lead", "move", "next", "stop", "log", "talk")
LEDGER_RECORDS = {"lead": "lead", "log": "action", "talk": "conversation"}
ALLOWED_IMPORTS = {"argparse", "ast", "datetime", "decimal", "importlib", "json", "os", "re", "string", "sys"}
NETWORK = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib",
           "xmlrpc", "asyncio", "requests", "webbrowser", "socketserver"}
PROCESS = {"subprocess", "multiprocessing", "ctypes", "pty", "signal", "threading", "concurrent"}
DYNAMIC = {"eval", "exec", "compile", "__import__"}
OS_PROCESS = ("system", "popen", "exec", "spawn", "fork", "kill", "startfile")
OS_ENVIRONMENT = ("environ", "getenv", "putenv", "unsetenv")
HEADINGS = {"h1": "# ", "h2": "## ", "h3": "### "}


class Command:
    """One command a skill adds: its name, the function that runs it and its options."""

    def __init__(self, name, run, options=(), write=False, document=False):
        self.name, self.run, self.options = name, run, tuple(options)
        self.write, self.document = write, document


class Skill:
    """What one skill is: where its data lives, what it may set and what it can do.

    "refer" says which of its findings another skill handles. "visits" is False for a skill no
    referral can point to: when it writes the venture file, nothing is noted on what the others referred.
    """

    def __init__(self, name, prog, version, package_dir, section, settable=(), ledger_commands=(),
                 lists=None, commands=(), check=None, on_move=None, refer=None, visits=True):
        self.name, self.prog, self.version = name, prog, version
        self.package_dir = package_dir
        self.scripts_dir = os.path.dirname(package_dir)
        self.data_dir = os.path.join(os.path.dirname(self.scripts_dir), "data")
        self.section = section
        self.settable = ("venture.",) + tuple(settable)
        self.ledger_commands = tuple(ledger_commands)
        self.lists = dict(lists or {})
        self.commands = list(commands)
        self.check = check
        self.on_move = on_move
        self.refer = refer
        self.visits = visits

    def read(self, name):
        with open(os.path.join(self.data_dir, name), encoding="utf-8") as handle:
            return json.load(handle, parse_float=Decimal)

    def sources(self):
        """The entry script and every module of the engine, for the self-check."""
        paths = [os.path.join(self.scripts_dir, self.prog + ".py")]
        for folder, _, names in os.walk(self.package_dir):
            paths.extend(os.path.join(folder, name) for name in sorted(names) if name.endswith(".py"))
        return sorted(paths)


class Context:
    """What a command works with: the tables, the venture file, the language and the date."""

    def __init__(self, skill, tables, shared, bank, strings, lang, data, today):
        self.skill, self.tables, self.shared, self.bank = skill, tables, shared, bank
        self.strings, self.lang, self.data, self.today = strings, lang, data, today
        self.vocab = dict(shared)
        self.vocab.update(tables)

    def t(self, key, **params):
        return self.strings.t(key, self.lang, **params)

    def name(self, table, item_id):
        """The name of one table row in the language asked."""
        return ledger.item(self.vocab[table], item_id)[self.lang]

    def rows(self, table):
        return [localized(entry, self.lang) for entry in self.vocab[table]]

    def own(self):
        """The skill's own section of the venture file."""
        return st.section(self.data, self.skill.section)

    def lead(self, lead_id):
        return ledger.lead_of(self.data, lead_id)

    def check(self, table, record, **params):
        """The findings a rule table raises for a record. The skill's tables come first, then the shared ones."""
        own = self.tables.get("rules", {})
        found = rules.check(own[table] if table in own else self.shared["rules"][table], record, self.today)
        for entry in found:
            entry["params"].update(params)
        return found

    def form(self, name, pairs, text=None, partial=False):
        """Values a command received as name=value, checked against one of the skill's forms."""
        spec = self.tables["forms"][name]
        values = ledger.parse(pairs)
        if text is not None:
            values[spec["stdin"]] = text
        return ledger.clean(spec, values, self.vocab, self.data, partial=partial)


def jsonable(value):
    if isinstance(value, Decimal):
        return out(value, 4)
    if isinstance(value, dict):
        return {key: jsonable(entry) for key, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(entry) for entry in value]
    return value


def localized(entry, lang):
    """One table row in one language: "he"/"en" become "text", "x_he"/"x_en" become "x"."""
    row = {}
    for key, value in entry.items():
        if key in LANGS:
            if key == lang:
                row["text"] = value
        elif key.endswith(tuple("_" + code for code in LANGS)):
            if key.endswith("_" + lang):
                row[key[:-3]] = value
        else:
            row[key] = value
    return row


def both(row, field=None):
    """A table row's text in every language, for a finding that is rendered later in the language asked."""
    if field is None:
        return {code: row[code] for code in LANGS}
    return {code: row["%s_%s" % (field, code)] for code in LANGS}


def line(row):
    """A table row's text in every language without its closing period, so that it can sit inside a sentence."""
    return {code: row[code].rstrip(".") for code in LANGS}


def _in_language(value, lang):
    if isinstance(value, dict) and all(code in value for code in LANGS):
        return value[lang]
    if isinstance(value, list):
        return ", ".join(str(_in_language(entry, lang)) for entry in value)
    return value


def localize(findings, lang):
    """Findings whose parameters are table rows get the row's text in the language asked."""
    done = []
    for entry in findings:
        copy = dict(entry)
        copy["params"] = {key: _in_language(value, lang) for key, value in entry["params"].items()}
        done.append(copy)
    return done


def _cell(value):
    return str(value).replace("|", "/").replace("\n", " ")


def markdown(blocks):
    """A document from blocks: ("h1", text), ("p", text), ("ul", items), ("ol", items), ("table", header, rows)."""
    lines = []
    for block in blocks:
        kind = block[0]
        if kind in HEADINGS:
            lines += [HEADINGS[kind] + block[1], ""]
        elif kind == "p":
            lines += [block[1], ""]
        elif kind == "ul":
            lines += ["- " + entry for entry in block[1]] + [""]
        elif kind == "ol":
            lines += ["%d. %s" % (number, entry) for number, entry in enumerate(block[1], 1)] + [""]
        elif kind == "table":
            lines.append("| " + " | ".join(block[1]) + " |")
            lines.append("|" + " --- |" * len(block[1]))
            lines += ["| " + " | ".join(_cell(cell) for cell in row) + " |" for row in block[2]] + [""]
        else:
            raise ValueError("unknown block %r" % (kind,))
    return "\n".join(lines).rstrip("\n") + "\n"


def record_specs(skill, tables, shared):
    """Every record command of a skill: the ledger records it uses, then its own."""
    specs = {name: shared["records"][LEDGER_RECORDS[name]]
             for name in skill.ledger_commands if name in LEDGER_RECORDS}
    specs.update(tables.get("records", {}))
    return specs


def build_parser(skill, tables, shared):
    parser = argparse.ArgumentParser(prog=skill.prog, description="%s engine %s" % (skill.name, skill.version))
    sub = parser.add_subparsers(dest="command", required=True)
    parser.command_names = []

    def add(name, state=True, write=False, document=False):
        command = sub.add_parser(name)
        parser.command_names.append(name)
        command.add_argument("--lang", choices=LANGS, default="he")
        if state:
            command.add_argument("--state", help="path of the venture file")
            command.add_argument("--today", help="the date to reason from, YYYY-MM-DD; the default is today")
        if write:
            command.add_argument("--write", action="store_true", help="save the venture file")
        if document:
            command.add_argument("--out", help="write the document to this file")
        return command

    add("init", write=True)
    add("interview").add_argument("--depth", choices=sorted(interview.DEPTHS), default="standard")
    answer = add("answer", write=True)
    answer.add_argument("--id", required=True)
    answer.add_argument("--text", default="")
    answer.add_argument("--stdin", action="store_true", help="read the answer from standard input")
    answer.add_argument("--skip", action="store_true")
    add("set", write=True).add_argument("pairs", nargs="+", metavar="path=value")
    for name, spec in record_specs(skill, tables, shared).items():
        command = add(name, write=True)
        if "{lead}" in spec["path"]:
            command.add_argument("--lead", required=True)
        if spec["shape"] == "list":
            command.add_argument("--add", action="store_true", help="file a new record")
            command.add_argument("--id", help="change the record with this id")
        if spec.get("stdin"):
            command.add_argument("--stdin", action="store_true", help="read one field from standard input")
        command.add_argument("pairs", nargs="*", metavar="field=value")
    if "move" in skill.ledger_commands:
        move = add("move", write=True)
        move.add_argument("--lead", required=True)
        move.add_argument("--stage", required=True)
        move.add_argument("--basis")
    if "next" in skill.ledger_commands:
        step = add("next", write=True)
        step.add_argument("--lead", required=True)
        step.add_argument("--text", required=True)
        step.add_argument("--due", required=True)
    if "stop" in skill.ledger_commands:
        halt = add("stop", write=True)
        halt.add_argument("--lead", required=True)
        halt.add_argument("--kind", required=True)
        halt.add_argument("--reason", required=True)
        halt.add_argument("--revisit")
        halt.add_argument("--note")
    for command in skill.commands:
        made = add(command.name, write=command.write, document=command.document)
        for flags, settings in command.options:
            made.add_argument(*flags, **settings)
    for name in sorted(skill.lists):
        add(name, state=False)
    add("doctor", state=False)
    return parser


def _persist(args, data, payload):
    if args.write:
        if not args.state:
            raise st.StateError("--write needs --state")
        st.save(args.state, data)
        payload["written"] = args.state
    else:
        payload["written"] = None
    return payload


def write_file(path, text):
    """Write an --out file, creating its folder when it is missing."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _emit(payload, strings, lang):
    found = payload.get("findings", [])
    payload["findings"] = strings.render(localize(found, lang), lang)
    payload.setdefault("status", status_of(found))
    sys.stdout.write(json.dumps(jsonable(payload), ensure_ascii=False, indent=2) + "\n")
    return exit_code(payload["status"])


def _parse_value(text):
    try:
        return json.loads(text, parse_float=Decimal)
    except ValueError:
        return text


def _interview(ctx, args):
    plan = interview.plan(ctx.bank, ctx.data, ctx.skill.section + ".answers", depth=args.depth)
    lang = ctx.lang
    return {"status": {"ask": "ask", "run_and_ask": "ask", "ready": "ok"}[plan["status"]],
            "interview": plan["status"], "open": plan["open"], "open_must": plan["open_must"],
            "answered": plan["answered"], "in_scope": plan["in_scope"],
            "next": [{"id": q["id"], "side": q["side"], "level": q["level"], "ask": q[lang],
                      "why": q["why_" + lang], "feeds": q["feeds"], "set": q.get("set", "")}
                     for q in plan["next"]]}


def _answer(ctx, args):
    if args.id not in {question["id"] for question in ctx.bank}:
        raise st.StateError("unknown question id %r" % (args.id,))
    text = (sys.stdin.read() if args.stdin else args.text).strip()
    if not args.skip and not text:
        raise st.StateError("an answer needs --stdin, --text or --skip")
    answers = ctx.own().setdefault("answers", {})
    if args.skip:
        answers[args.id] = {"skipped": True, "at": ctx.today}
    else:
        answers[args.id] = {"text": text, "at": ctx.today}
    return {"recorded": args.id}


def fixed_choices(tables, shared):
    """Facts that take one of a fixed set of values: path to the table that lists them."""
    choices = dict(shared.get("choices", {}))
    choices.update(tables.get("choices", {}))
    return choices


def _set(ctx, args):
    choices = fixed_choices(ctx.tables, ctx.shared)
    changed = []
    for pair in args.pairs:
        path, separator, raw = pair.partition("=")
        if not separator or not path.startswith(ctx.skill.settable) or path.endswith("."):
            raise st.StateError("cannot set %r: only paths under %s can be set"
                                % (path, ", ".join(ctx.skill.settable)))
        value = _parse_value(raw)
        if path in choices and value not in ledger.ids(ctx.vocab[choices[path]]):
            raise st.StateError("%s must be one of: %s" % (path, ", ".join(ledger.ids(ctx.vocab[choices[path]]))))
        st.put(ctx.data, path, value)
        changed.append(path)
    return {"changed": changed}


def _record(ctx, args, name, spec):
    """Add, change or show records of one kind, as its spec describes them."""
    lead = getattr(args, "lead", None)
    if lead:
        ctx.lead(lead)
    values = ledger.parse(args.pairs)
    if getattr(args, "stdin", False):
        values[spec["stdin"]] = sys.stdin.read()
    path = ledger.place(spec, lead)
    if spec["shape"] == "map":
        if values:
            ledger.node_at(ctx.data, path).update(ledger.clean_map(spec, values, ctx.vocab))
        return {"record": st.get(ctx.data, path) or {}}
    if spec["shape"] == "single":
        if values:
            ledger.change(ledger.node_at(ctx.data, path),
                          ledger.clean(spec, values, ctx.vocab, ctx.data, partial=True), ctx.today)
        return {"record": st.get(ctx.data, path) or {}}
    if args.add and args.id:
        raise st.StateError("give --add or --id, not both")
    if args.add:
        record = ledger.clean(spec, values, ctx.vocab, ctx.data)
        if name == "lead":
            return {"added": ledger.new_lead(ctx.data, ctx.shared, record, ctx.today)}
        if name == "log":
            return {"added": ledger.new_action(ctx.data, ctx.shared, record, ctx.today)}
        if name == "talk":
            talk = ledger.new_conversation(ctx.data, ctx.shared, record, ctx.today)
            logged = None
            if talk.get("minutes") is not None:
                effort = {"date": talk["date"], "kind": "call", "minutes": talk["minutes"], "note": talk["id"]}
                if talk.get("lead"):
                    effort["lead"] = talk["lead"]
                logged = ledger.new_action(ctx.data, ctx.shared, effort, ctx.today)["id"]
            return {"added": talk, "logged": logged}
        return {"added": ledger.add(ledger.rows_at(ctx.data, path), spec["prefix"], record, ctx.today)}
    if args.id:
        record = ledger.find(st.get(ctx.data, path) or [], args.id)
        return {"changed": ledger.change(record, ledger.clean(spec, values, ctx.vocab, ctx.data, partial=True),
                                         ctx.today)}
    if values:
        raise st.StateError("give --add for a new record, or --id to change one")
    rows = st.get(ctx.data, path) or []
    if name == "lead":
        rows = [ledger.lead_view(ctx.data, ctx.shared, lead_row, ctx.today) for lead_row in rows]
    return {"records": rows}


def _ledger(ctx, args, name):
    lead = ctx.lead(args.lead)
    found = []
    if name == "move":
        if ctx.skill.on_move:
            found = ctx.skill.on_move(ctx, lead, args.stage)
        if status_of(found) != "stop":
            ledger.move(lead, ctx.shared, args.stage, ctx.today, basis=args.basis)
    elif name == "next":
        ledger.set_next(lead, args.text, args.due)
    else:
        ledger.stop(lead, ctx.shared, args.kind, args.reason, ctx.today, revisit=args.revisit, note=args.note)
    return {"lead": ledger.lead_view(ctx.data, ctx.shared, lead, ctx.today), "findings": found}


def run(skill, args, tables, shared, parser):
    bank = skill.read("interview.json")["questions"]
    table = dict(shared.get("strings", {}))
    table.update(skill.read("i18n.json")["strings"])
    strings = Strings(table)
    lang, name = args.lang, args.command
    payload = {"command": name, "skill": skill.name, "version": skill.version}

    if name == "doctor":
        payload.update(questions=len(bank), strings=len(table), commands=len(parser.command_names))
        payload.update(selfcheck(skill, tables, shared, bank, table))
        return _emit(payload, strings, lang)
    if name in skill.lists:
        vocab = dict(shared)
        vocab.update(tables)
        payload.update(items=[localized(entry, lang) for entry in vocab[skill.lists[name]]], findings=[])
        return _emit(payload, strings, lang)
    if name == "init":
        payload.update(findings=[])
        return _emit(_persist(args, st.new_state(), payload), strings, lang)

    today = args.today or st.today()
    if not st.is_date(today):
        raise st.StateError("--today is a date, written YYYY-MM-DD")
    data = st.load(args.state) if args.state else st.new_state()
    ctx = Context(skill, tables, shared, bank, strings, lang, data, today)
    specs = record_specs(skill, tables, shared)
    custom = {command.name: command for command in skill.commands}
    if name == "interview":
        payload.update(_interview(ctx, args), findings=[])
        return _emit(payload, strings, lang)
    if name == "answer":
        payload.update(_answer(ctx, args), findings=[])
    elif name == "set":
        payload.update(_set(ctx, args), findings=[])
    elif name in specs:
        payload.update(_record(ctx, args, name, specs[name]), findings=[])
    elif name in ("move", "next", "stop"):
        payload.update(_ledger(ctx, args, name))
    else:
        command = custom[name]
        payload.update(command.run(ctx, args))
        payload.setdefault("findings", [])
        if command.document:
            text = markdown(payload.pop("blocks"))
            if not args.out:
                sys.stdout.write(text)
                return exit_code(status_of(payload["findings"]))
            write_file(args.out, text)
            payload["out"] = args.out
        if not command.write:
            return _emit(payload, strings, lang)
    if skill.visits:
        referrals.record(data, skill.name, skill.refer(ctx) if skill.refer else [], today)
    return _emit(_persist(args, data, payload), strings, lang)


def inspect_sources(paths, own):
    """The modules the engine imports and the risky calls it makes, read from the source itself."""
    imports, calls = set(), set()
    for path in paths:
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
    imports.discard(own)
    return sorted(imports), sorted(calls)


def _fields(text):
    return sorted({name for _, name, _, _ in string.Formatter().parse(text) if name})


def _both_languages(node, where):
    """Every text in a table that is written in one language and not in the other."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "he" or key.endswith("_he"):
                twin = key[:-2] + "en"
                if not value or not node.get(twin):
                    found.append("%s has a text that is not in both languages" % where)
            found += _both_languages(value, "%s.%s" % (where, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            label = value.get("id", index) if isinstance(value, dict) else index
            found += _both_languages(value, "%s.%s" % (where, label))
    return found


def check_data(skill, tables, shared, bank, strings):
    """Problems in the data files, as plain sentences. An empty list means sound."""
    problems, seen = [], set()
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
            if not pair.startswith(skill.settable) or "=" not in pair:
                problems.append("question %s has a set hint outside what can be set" % qid)
    for key, entry in strings.items():
        if any(not entry.get(lang) for lang in LANGS):
            problems.append("string %s is missing a language" % key)
        elif _fields(entry["he"]) != _fields(entry["en"]):
            problems.append("string %s has different placeholders in Hebrew and English" % key)
    problems += _both_languages(tables, "tables") + _both_languages(shared, "shared")
    vocab = dict(shared)
    vocab.update(tables)
    for key in sorted(set(tables) & set(shared) - {"version", "records", "choices", "rules"}):
        problems.append("table %s is in the skill and in the shared tables" % key)
    for source in (shared, tables):
        for name, table in sorted(source.get("rules", {}).items()):
            problems += rules.problems(table, name)
            for rule in table if isinstance(table, list) else []:
                if "finding.%s" % rule.get("code") not in strings:
                    problems.append("rule %s in %s has no text" % (rule.get("code"), name))
    problems += ledger.problems(shared.get("records", {}), vocab, "the shared tables")
    problems += ledger.problems(tables.get("records", {}), vocab, "the skill's tables")
    problems += ledger.problems(tables.get("forms", {}), vocab, "the skill's forms")
    for command, key in sorted(skill.lists.items()):
        if key not in vocab:
            problems.append("command %s lists a table that does not exist: %s" % (command, key))
    raised = {rule.get("code") for table in tables.get("rules", {}).values() if isinstance(table, list)
              for rule in table}
    for row in tables.get("refers", []):
        if row.get("code") not in raised:
            problems.append("the refers table names a finding no rule raises: %s" % row.get("code"))
    if bool(tables.get("refers")) != bool(skill.refer):
        problems.append("a skill refers onward with a refers table and a refer function, both or neither")
    if skill.refer and not skill.visits:
        problems.append("a skill that refers onward also records its visits")
    for path, key in sorted(fixed_choices(tables, shared).items()):
        if key not in vocab:
            problems.append("%s takes its values from a table that does not exist: %s" % (path, key))
    if skill.check:
        problems += skill.check(tables, shared, strings)
    return problems


def selfcheck(skill, tables, shared, bank, strings):
    imports, calls = inspect_sources(skill.sources(), os.path.basename(skill.package_dir))
    problems = check_data(skill, tables, shared, bank, strings)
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


def main(skill, argv=None):
    try:
        tables, shared = skill.read("tables.json"), skill.read("shared.json")
        parser = build_parser(skill, tables, shared)
    except (OSError, ValueError, KeyError) as error:
        sys.stderr.write("%s: the skill's data cannot be read: %s\n" % (skill.prog, error))
        return EXIT_ERROR
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return EXIT_ERROR if stop.code else 0
    try:
        return run(skill, args, tables, shared, parser)
    except (st.StateError, OSError, ValueError) as error:
        sys.stderr.write("%s: %s\n" % (skill.prog, error))
        return EXIT_ERROR
    except Exception as error:  # an internal fault must never look like "ask" (1) or "stop" (2)
        sys.stderr.write("%s: internal error: %s: %s\n" % (skill.prog, type(error).__name__, error))
        return EXIT_ERROR
