"""The interview engine: which questions to ask the founder next.

A question bank is a list of questions. Each one says why it is asked, what it
feeds, how deep it is (1 must, 2 sharpens, 3 depth) and when it is relevant.
The engine picks; the model only asks and records. Mandatory questions first,
at most a few per round, and the founder may stop at any point.
"""

from . import state as st

DEPTHS = {"quick": 1, "standard": 2, "deep": 3}
OPERATORS = ("exists", "missing", "eq", "in")
_EMPTY = (None, "", [], {})


def holds(condition, data):
    value = st.get(data, condition["path"])
    operator = condition["op"]
    if operator == "exists":
        return value not in _EMPTY
    if operator == "missing":
        return value in _EMPTY
    if operator == "eq":
        return value == condition["value"]
    if operator == "in":
        return value in condition["value"]
    raise ValueError("unknown operator %r" % (operator,))


def relevant(question, data):
    return all(holds(condition, data) for condition in question.get("when", []))


def plan(bank, data, answers_path, depth="standard", per_round=3):
    """Pick the next questions. Returns status ask, run_and_ask or ready."""
    if depth not in DEPTHS:
        raise ValueError("unknown depth %r" % (depth,))
    answers = st.get(data, answers_path, {}) or {}
    limit = DEPTHS[depth]
    in_scope = [q for q in bank if q["level"] <= limit and relevant(q, data)]
    open_questions = [q for q in in_scope if q["id"] not in answers]
    open_questions.sort(key=lambda q: q["level"])
    must = [q for q in open_questions if q["level"] == 1]
    if must:
        status = "ask"
    elif open_questions:
        status = "run_and_ask"
    else:
        status = "ready"
    return {
        "status": status,
        "next": open_questions[:per_round],
        "open": len(open_questions),
        "open_must": len(must),
        "answered": len(in_scope) - len(open_questions),
        "in_scope": len(in_scope),
    }
