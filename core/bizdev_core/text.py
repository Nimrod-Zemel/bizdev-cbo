"""Findings and the strings that render them.

A finding has a code, a severity and parameters. Severity is one of:
  note  information, nothing to do
  ask   a question for the founder; never an error, the founder decides
  stop  the calculation cannot or must not continue
Every string a person reads comes from a string table with Hebrew and English.
"""

SEVERITIES = ("note", "ask", "stop")
EXIT_OK, EXIT_ASK, EXIT_STOP, EXIT_ERROR = 0, 1, 2, 10


def finding(code, severity, **params):
    if severity not in SEVERITIES:
        raise ValueError("unknown severity %r" % (severity,))
    return {"code": code, "severity": severity, "params": params}


def status_of(findings):
    severities = {item["severity"] for item in findings}
    if "stop" in severities:
        return "stop"
    if "ask" in severities:
        return "ask"
    return "ok"


def exit_code(status):
    return {"ok": EXIT_OK, "ask": EXIT_ASK, "stop": EXIT_STOP}[status]


class Strings:
    def __init__(self, table):
        self.table = table

    def t(self, key, lang="he", **params):
        entry = self.table.get(key)
        if entry is None:
            raise KeyError("no text for %r" % (key,))
        template = entry.get(lang) or entry["en"]
        return template.format(**params)

    def render(self, findings, lang="he"):
        rendered = []
        for item in findings:
            copy = dict(item)
            copy["text"] = self.t("finding." + item["code"], lang, **item["params"])
            rendered.append(copy)
        return rendered
