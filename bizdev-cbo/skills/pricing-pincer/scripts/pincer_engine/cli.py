"""Command line for the pricing-pincer engine.

Exit codes: 0 ok, 1 questions for the founder, 2 stop, 10 usage or internal error.
A file is written only with --write (the venture file) or --out (a packet or report).
"""

import argparse
import json
import os
import sys
from decimal import Decimal

from . import __version__, calc, doctor, handoff, report, tables as tb
from ._core import interview, referrals, state as st
from ._core.money import out, positive
from ._core.text import EXIT_ERROR, Strings, exit_code, status_of

SKILL = "pricing-pincer"
SETTABLE = doctor.SETTABLE
LANGS = doctor.LANGS
VIEWS = {"cost": calc.cost_picture, "value": calc.value_picture, "corridor": calc.corridor,
         "evidence": calc.evidence_view, "pilot": calc.pilot_check,
         "wtp": lambda data, tables: calc.wtp_band(data),
         "discounts": lambda data, tables: calc.discounts_check(data)}
LISTS = {"discovery": "discovery", "postmortem": "postmortem", "investor": "investor_questions",
         "metrics": "metrics", "benchmarks": "margin_benchmarks"}


def jsonable(value):
    if isinstance(value, Decimal):
        return out(value, 4)
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    return value


def _localized(item, lang):
    """One table row in one language: "he"/"en" become "text", "x_he"/"x_en" become "x"."""
    row = {}
    for key, value in item.items():
        if key in LANGS:
            if key == lang:
                row["text"] = value
        elif key.endswith(tuple("_" + code for code in LANGS)):
            if key.endswith("_" + lang):
                row[key[:-3]] = value
        else:
            row[key] = value
    return row


def _load(path):
    return st.load(path) if path else st.new_state()


def _emit(payload, strings, tables, lang):
    findings = payload.get("findings", [])
    payload["findings"] = strings.render(report.localize(findings, tables, lang), lang)
    payload.setdefault("status", status_of(findings))
    sys.stdout.write(json.dumps(jsonable(payload), ensure_ascii=False, indent=2) + "\n")
    return exit_code(payload["status"])


def refer(data, tables):
    """What pricing refers on to another skill: a negative corridor, and a corridor that rests on unproven value."""
    return referrals.from_findings(tables["refers"], calc.corridor(data, tables)["findings"])


def _persist(args, data, payload, tables):
    if getattr(args, "write", False):
        if not args.state:
            raise st.StateError("--write needs --state")
        referrals.record(data, SKILL, refer(data, tables), st.today())
        st.save(args.state, data)
        payload["written"] = args.state
    else:
        payload["written"] = None
    return payload


def _write(path, text):
    """Write an --out file, creating its folder when it is missing."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _parse_value(text):
    try:
        return json.loads(text, parse_float=Decimal)
    except ValueError:
        return text


def _choices(tables):
    """Facts that take one of a fixed set of values."""
    return {"venture.business_model": sorted(tables["business_models"]),
            "pricing.basis.unit": list(calc.UNITS), "pricing.basis.period": list(calc.PERIODS)}


def build_parser():
    parser = argparse.ArgumentParser(prog="pincer", description="pricing-pincer engine %s" % __version__)
    sub = parser.add_subparsers(dest="command", required=True)
    parser.command_names = []

    def add(name, state=True, write=False):
        command = sub.add_parser(name)
        parser.command_names.append(name)
        if state:
            command.add_argument("--state", help="path of the venture file")
        command.add_argument("--lang", choices=LANGS, default="he")
        if write:
            command.add_argument("--write", action="store_true", help="save the venture file")
        return command

    add("init", write=True)
    add("interview").add_argument("--depth", choices=sorted(interview.DEPTHS), default="standard")
    answer = add("answer", write=True)
    answer.add_argument("--id", required=True)
    answer.add_argument("--text", default="")
    answer.add_argument("--stdin", action="store_true", help="read the answer from standard input")
    answer.add_argument("--skip", action="store_true")
    add("set", write=True).add_argument("pairs", nargs="+", metavar="path=value")
    packet = add("packet")
    packet.add_argument("role", choices=handoff.ROLES)
    packet.add_argument("--out")
    intake = add("intake", write=True)
    intake.add_argument("role", choices=handoff.ROLES)
    intake.add_argument("--handoff", required=True)
    for name in sorted(VIEWS):
        add(name)
    add("roi").add_argument("--price", action="append", default=[])
    candidate = add("candidate", write=True)
    candidate.add_argument("--add", action="append", default=[], metavar="label=price")
    candidate.add_argument("--clear", action="store_true")
    add("report").add_argument("--out")
    page = add("equation")
    page.add_argument("--price")
    page.add_argument("--out")
    for name in sorted(LISTS):
        add(name, state=False)
    add("doctor", state=False)
    return parser


def run(args):
    tables, bank, strings = tb.tables(), tb.bank(), Strings(tb.strings())
    lang, name = args.lang, args.command
    payload = {"command": name, "version": __version__}

    if name == "doctor":
        payload.update(questions=len(bank), cost_groups=len(tables["cost_groups"]),
                       strings=len(strings.table), commands=len(build_parser().command_names))
        payload.update(doctor.selfcheck(tables, bank, strings.table))
        return _emit(payload, strings, tables, lang)
    if name in LISTS:
        payload.update(items=[_localized(item, lang) for item in tables[LISTS[name]]], findings=[])
        return _emit(payload, strings, tables, lang)
    if name == "init":
        payload.update(findings=[])
        return _emit(_persist(args, st.new_state(), payload, tables), strings, tables, lang)

    data = _load(args.state)
    if name == "interview":
        plan = interview.plan(bank, data, "pricing.answers", depth=args.depth)
        payload.update(status={"ask": "ask", "run_and_ask": "ask", "ready": "ok"}[plan["status"]],
                       interview=plan["status"], open=plan["open"], open_must=plan["open_must"],
                       answered=plan["answered"], in_scope=plan["in_scope"],
                       next=[{"id": q["id"], "side": q["side"], "level": q["level"],
                              "ask": q[lang], "why": q["why_" + lang], "feeds": q["feeds"],
                              "set": q.get("set", "")}
                             for q in plan["next"]], findings=[])
        return _emit(payload, strings, tables, lang)
    if name == "answer":
        if args.id not in {question["id"] for question in bank}:
            raise st.StateError("unknown question id %r" % (args.id,))
        text = (sys.stdin.read() if args.stdin else args.text).strip()
        if not args.skip and not text:
            raise st.StateError("an answer needs --stdin, --text or --skip")
        answers = data["pricing"].setdefault("answers", {})
        if args.skip:
            answers[args.id] = {"skipped": True, "at": st.today()}
        else:
            answers[args.id] = {"text": text, "at": st.today()}
        payload.update(recorded=args.id, findings=[])
        return _emit(_persist(args, data, payload, tables), strings, tables, lang)
    if name == "set":
        changed = []
        for pair in args.pairs:
            path, separator, raw = pair.partition("=")
            if not separator or not path.startswith(SETTABLE) or path.endswith("."):
                raise st.StateError("cannot set %r: only paths under %s can be set"
                                    % (path, ", ".join(SETTABLE)))
            value = _parse_value(raw)
            allowed = _choices(tables).get(path)
            if allowed is not None and value not in allowed:
                raise st.StateError("%s must be one of: %s" % (path, ", ".join(allowed)))
            st.put(data, path, value)
            changed.append(path)
        payload.update(changed=changed, findings=[])
        return _emit(_persist(args, data, payload, tables), strings, tables, lang)
    if name == "packet":
        body = handoff.packet(data, tables, bank, args.role)
        if args.out:
            _write(args.out, st.dumps(body))
            payload.update(written=args.out, findings=[])
        else:
            payload.update(packet=body, findings=[])
        return _emit(payload, strings, tables, lang)
    if name == "intake":
        with open(args.handoff, encoding="utf-8") as handle:
            try:
                document = json.loads(handle.read(), parse_float=Decimal)
            except ValueError:
                document = None
        findings, changed = handoff.intake(data, tables, bank, args.role, document)
        payload.update(accepted=changed, findings=findings)
        if changed:
            _persist(args, data, payload, tables)
            view = {"cost": calc.cost_picture, "value": calc.value_picture,
                    "evidence": calc.evidence_view}[args.role](data, tables)
            payload["findings"] = findings + view["findings"]
            payload["after"] = {key: view[key] for key in view if key not in ("findings", "status")}
        return _emit(payload, strings, tables, lang)
    if name in VIEWS:
        payload.update(VIEWS[name](data, tables))
        return _emit(payload, strings, tables, lang)
    if name == "roi":
        payload.update(calc.roi_table(data, tables, prices=args.price or None))
        factors = tables["position_factors"]
        payload["weigh"] = {side: [item[lang] for item in factors[side]] for side in ("higher", "lower")}
        return _emit(payload, strings, tables, lang)
    if name == "candidate":
        candidates = [] if args.clear else list(st.get(data, "pricing.candidates", []) or [])
        for pair in args.add:
            label, separator, raw = pair.rpartition("=")
            price = _parse_value(raw)
            if not separator or positive(price) is None:
                raise st.StateError("a candidate is written label=price, with a price above zero")
            candidates.append({"id": "p%d" % (len(candidates) + 1), "label": label, "price": price})
        data["pricing"]["candidates"] = candidates
        payload.update(candidates=candidates, findings=[])
        return _emit(_persist(args, data, payload, tables), strings, tables, lang)
    if name == "report":
        text = report.render(data, tables, strings, lang)
        if args.out:
            _write(args.out, text)
            payload.update(written=args.out, findings=[])
            return _emit(payload, strings, tables, lang)
        sys.stdout.write(text)
        return exit_code(calc.corridor(data, tables)["status"])
    if name == "equation":
        text, findings = report.equation(data, tables, strings, lang, price=args.price)
        if text is None:
            payload.update(findings=findings)
            return _emit(payload, strings, tables, lang)
        if args.out:
            _write(args.out, text)
            payload.update(written=args.out, findings=[])
            return _emit(payload, strings, tables, lang)
        sys.stdout.write(text)
        return 0
    raise st.StateError("unknown command %r" % (name,))


def main(argv=None):
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return EXIT_ERROR if stop.code else 0
    try:
        return run(args)
    except (st.StateError, OSError, ValueError) as error:
        sys.stderr.write("pincer: %s\n" % (error,))
        return EXIT_ERROR
    except Exception as error:  # an internal fault must never look like "ask" (1) or "stop" (2)
        sys.stderr.write("pincer: internal error: %s: %s\n" % (type(error).__name__, error))
        return EXIT_ERROR
