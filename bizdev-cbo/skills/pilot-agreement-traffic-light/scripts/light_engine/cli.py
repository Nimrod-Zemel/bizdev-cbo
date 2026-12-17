"""The command line of the engine.

    python3 light.py <command> --state pilot.json --lang he

Exit codes: 0 ok, 1 something is left to complete, 10 error. Commands print
JSON, except card, plan and brief, which print Markdown. A file is written
only with --write (the agreement file) or --out (a page), and never inside
the skill's own folder.
"""

import argparse
import json
import os
import sys

from . import __version__, evidence, render, store, tables, verdict
from .tables import UNREAD

EXIT_OK, EXIT_ASK, EXIT_ERROR = 0, 1, 10
SKILL = os.path.dirname(tables.DATA)
PAGES = ("card", "plan", "brief")
COMMANDS = ("init", "set", "round", "checks", "mark", "position", "review", "card", "plan", "brief", "diff",
            "question", "clauses", "legend", "doctor")


class Problem(Exception):
    """Something the command cannot go on with, as a string key and its blanks."""

    def __init__(self, code, **params):
        Exception.__init__(self, code)
        self.code, self.params = code, params


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Problem("usage", detail=message)


def parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--state")
    shared.add_argument("--lang", choices=tables.LANGS, default="he")
    shared.add_argument("--write", action="store_true")
    top = _Parser(prog="light.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--version", action="version", version=__version__)
    commands = top.add_subparsers(dest="command", parser_class=_Parser)
    made = {name: commands.add_parser(name, parents=[shared]) for name in COMMANDS}
    for name in ("init", "set", "position"):
        made[name].add_argument("pairs", nargs="*")
    made["round"].add_argument("--source", default="draft")
    made["round"].add_argument("--text")
    made["round"].add_argument("--stdin", action="store_true")
    made["round"].add_argument("--label", default="")
    made["round"].add_argument("--date")
    made["mark"].add_argument("--file")
    made["mark"].add_argument("--stdin", action="store_true")
    for name in ("checks", "mark", "position", "review") + PAGES:
        made[name].add_argument("--round")
    for name in PAGES:
        made[name].add_argument("--out")
    made["diff"].add_argument("--old")
    made["diff"].add_argument("--new")
    made["question"].add_argument("text", nargs="?")
    return top


def _inside(path, folder):
    """True when a path is the folder or anything under it, through links."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def _load(args):
    if not args.state:
        raise Problem("no_state")
    try:
        return store.load(args.state)
    except (OSError, store.StoreError) as error:
        raise Problem("unreadable", detail=str(error))


def _save(args, data, book):
    """Write the agreement file when --write was given. Returns the note that says which happened."""
    if not args.write:
        return book.t("note.not_saved", args.lang)
    if _inside(args.state, SKILL):
        raise Problem("inside")
    store.save(args.state, data)
    return book.t("note.saved", args.lang, path=args.state)


def _pairs(pairs):
    found = []
    for pair in pairs:
        name, separator, value = pair.partition("=")
        if not separator or not name:
            raise Problem("pair", pair=pair)
        found.append((name, value))
    return found


def _facts(data, pairs):
    for name, value in _pairs(pairs):
        if name not in store.FACTS:
            raise Problem("field", field=name, fields=", ".join(store.FACTS))
        data[name] = value.strip()


def _round(data, ident):
    if not data["rounds"]:
        raise Problem("no_rounds")
    row = store.round_of(data, ident)
    if row is None:
        raise Problem("round", round=ident, rounds=", ".join(item["id"] for item in data["rounds"]))
    return row


def _unread(book, row):
    return [check["id"] for check in book.tables["checks"] if check["id"] not in row["answers"]]


def as_file(text, lang):
    """A page as it is written to a file: a Hebrew page is wrapped so that it reads right to left."""
    return '<div dir="rtl">\n\n%s\n</div>\n' % text if lang == "he" else text


def _page(args, text, book):
    """Print a page, or write it with --out."""
    if not args.out:
        return {"_text": text}
    if _inside(args.out, SKILL):
        raise Problem("inside")
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(as_file(text, args.lang))
    return {"note": book.t("note.saved", args.lang, path=args.out)}


def _init(args, book, stdin):
    if not args.state:
        raise Problem("no_state")
    if os.path.exists(args.state):
        raise Problem("exists", path=args.state)
    data = store.new()
    _facts(data, args.pairs)
    return {"note": _save(args, data, book), "partner": data["partner"], "pilot": data["pilot"]}


def _set(args, book, stdin):
    data = _load(args)
    _facts(data, args.pairs)
    return {"note": _save(args, data, book), "partner": data["partner"], "pilot": data["pilot"]}


def _add_round(args, book, stdin):
    data = _load(args)
    if args.source not in book.ids("sources"):
        raise Problem("source", source=args.source, sources=", ".join(book.ids("sources")))
    if args.text:
        try:
            with open(args.text, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError) as error:
            raise Problem("unreadable", detail=str(error))
    elif args.stdin:
        text = stdin.read()
    else:
        text = ""
    text = text.strip()
    if not text:
        raise Problem("no_text")
    if len(text) > book.limits["text_max"]:
        raise Problem("text_long", chars=len(text), limit=book.limits["text_max"])
    date = args.date or store.today()
    if not store.is_date(date):
        raise Problem("date", date=date)
    row = store.add_round(data, text, args.source, date, args.label.strip())
    note = _save(args, data, book)
    return {"round": row["id"], "chars": len(text), "sha256": row["sha256"],
            "recorded": book.t("note.round", args.lang, round=row["id"], chars=len(text)), "note": note}


def _checks(args, book, stdin):
    data = _load(args) if args.state else None
    row = _round(data, args.round) if data and (data["rounds"] or args.round) else None
    rows = []
    for check in book.tables["checks"]:
        clause = book.row("clauses", check["clause"])
        item = {"check": check["id"], "clause": clause["id"], "clause_name": clause[args.lang],
                "tier": book.name("tiers", clause["tier"], args.lang), "question": check[args.lang],
                "answers": book.allowed(check)}
        if row is not None:
            item["recorded"] = row["answers"].get(check["id"])
        rows.append(item)
    answers = [{"answer": item["id"], "means": item[args.lang], "needs_quote": item["quote"]} for item in book.tables["answers"]]
    return {"answers": answers, "limits": book.limits, "checks": rows}


def _mark(args, book, stdin):
    data = _load(args)
    row = _round(data, args.round)
    try:
        if args.file:
            with open(args.file, encoding="utf-8") as handle:
                entries = json.loads(handle.read())
        else:
            entries = json.loads(stdin.read() if args.stdin else "")
    except (OSError, ValueError) as error:
        raise Problem("answers", detail=str(error))
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise Problem("answers", detail="not a list of records")
    accepted, refused = evidence.record(entries, row, book)
    for item in refused:
        item["text"] = book.t("refused." + item["code"], args.lang, **item["params"])
    note = _save(args, data, book)
    unread = _unread(book, row)
    return {"_exit": EXIT_ASK if refused or unread else EXIT_OK, "round": row["id"], "accepted": accepted,
            "refused": refused, "unread": unread,
            "marked": book.t("note.marked", args.lang, accepted=len(accepted), rejected=len(refused)), "note": note}


def _position(args, book, stdin):
    data = _load(args)
    row = _round(data, args.round)
    for clause, position in _pairs(args.pairs):
        if clause not in book.ids("clauses"):
            raise Problem("clause", clause=clause)
        if position not in book.ids("positions"):
            raise Problem("position", position=position, positions=", ".join(book.ids("positions")))
        row["positions"][clause] = position
    return {"note": _save(args, data, book), "round": row["id"], "positions": row["positions"]}


def _review(args, book, stdin):
    row = _round(_load(args), args.round)
    lines = verdict.review(book, row)
    color, sentence = render.summary(book, lines, args.lang)
    for line in lines:
        line["clause_name"] = book.name("clauses", line["clause"], args.lang)
        line["state_name"] = book.name("states", line["state"], args.lang)
        if line["state"] != UNREAD:
            line["advice"] = book.t("advice.%s.%s" % (line["tier"], line["state"]), args.lang)
    return {"_exit": EXIT_ASK if color is None else EXIT_OK, "round": row["id"], "overall": color, "summary": sentence,
            "recommendation_only": book.t("standing.recommendation", args.lang),
            "score": verdict.score(book, lines), "actions": verdict.tally(book, lines), "clauses": lines}


def _card(args, book, stdin):
    data = _load(args)
    row = _round(data, args.round)
    result = _page(args, render.card(book, data, row, args.lang), book)
    result["_exit"] = EXIT_ASK if _unread(book, row) else EXIT_OK
    return result


def _plan(args, book, stdin):
    data = _load(args) if args.state else store.new()
    row = _round(data, args.round) if data["rounds"] or args.round else None
    return _page(args, render.plan(book, data, row, args.lang), book)


def _brief(args, book, stdin):
    data = _load(args)
    row = _round(data, args.round)
    return _page(args, render.brief(book, data, row, args.lang), book)


def _diff(args, book, stdin):
    data = _load(args)
    new = _round(data, args.new)
    if args.old:
        old = _round(data, args.old)
    else:
        place = data["rounds"].index(new)
        old = data["rounds"][place - 1] if place else new
    if old["id"] == new["id"]:
        raise Problem("same_round")
    return render.moves(book, old, new, args.lang)


def _question(args, book, stdin):
    data = _load(args)
    if args.text is None:
        return {"questions": data["questions"]}
    text = args.text.strip()
    if not text:
        raise Problem("question")
    data["questions"].append(text)
    return {"note": _save(args, data, book), "questions": data["questions"]}


def _clauses(args, book, stdin):
    lang, rows = args.lang, []
    for tier in book.tables["tiers"]:
        own = [{"clause": clause["id"], "name": clause[lang], "why": clause["why_" + lang],
                "checks": [check["short_" + lang] for check in book.checks_of(clause["id"])]}
               for clause in book.tables["clauses"] if clause["tier"] == tier["id"]]
        rows.append({"tier": tier["id"], "name": tier[lang], "guide": tier["guide_" + lang], "use": tier["use_" + lang],
                     "clauses": own})
    return {"tiers": rows}


def _legend(args, book, stdin):
    lang, rows = args.lang, []
    for tier in book.ids("tiers"):
        for state, color in book.tables["verdict"][tier].items():
            rows.append({"tier": book.name("tiers", tier, lang), "state": book.name("states", state, lang),
                         "mark": book.row("colors", color)["mark"], "color": book.name("colors", color, lang),
                         "suggested": book.name("action_names", book.tables["actions"][tier][color], lang)})
    return {"intro": book.t("legend.intro", lang), "recommendation_only": book.t("standing.recommendation", lang),
            "rows": rows}


def _doctor(args, book, stdin):
    found = tables.problems(book)
    if found:
        raise Problem("doctor", detail="; ".join(found))
    return {"version": __version__, "clauses": len(book.tables["clauses"]), "checks": len(book.tables["checks"]),
            "strings": len(book.strings)}


RUN = {"init": _init, "set": _set, "round": _add_round, "checks": _checks, "mark": _mark, "position": _position,
       "review": _review, "card": _card, "plan": _plan, "brief": _brief, "diff": _diff, "question": _question,
       "clauses": _clauses, "legend": _legend, "doctor": _doctor}


def _fail(stdout, code, text):
    stdout.write(json.dumps({"status": "error", "error": code, "text": text}, ensure_ascii=False, indent=2) + "\n")
    return EXIT_ERROR


def main(argv, stdin=None, stdout=None):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    book = tables.read()
    try:
        args = parser().parse_args(argv)
        if not args.command:
            raise Problem("usage", detail="a command is needed: " + ", ".join(COMMANDS))
    except Problem as problem:
        return _fail(stdout, problem.code, problem.params["detail"])
    try:
        result = RUN[args.command](args, book, stdin)
    except Problem as problem:
        return _fail(stdout, problem.code, book.t("error." + problem.code, args.lang, **problem.params))
    code = result.pop("_exit", EXIT_OK)
    if "_text" in result:
        stdout.write(result["_text"])
        return code
    payload = {"status": "ask" if code == EXIT_ASK else "ok", "command": args.command}
    payload.update(result)
    stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return code
