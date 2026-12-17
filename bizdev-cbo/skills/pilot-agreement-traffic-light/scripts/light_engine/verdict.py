"""The verdict: from recorded answers to a state, a color and a suggested action.

Nothing here is a judgement call. The state of a clause follows from the
answers to its checks. The color follows from the tier of the clause and its
state, by the table in data/tables.json. The overall color is the worst color
on the card. Change the table and the colors change; the code stays.
"""

from .tables import UNREAD

REFUSED = "refused"


def state_of(checks, answers, position):
    """Where one clause stands: met, partial, absent, against, refused, or unread."""
    given = [answers.get(check["id"], {}).get("answer") for check in checks]
    if None in given:
        base = UNREAD
    elif "no" in given:
        base = "against"
    elif all(answer == "yes" for answer in given):
        base = "met"
    elif "yes" in given:
        base = "partial"
    else:
        base = "absent"
    if position == REFUSED and base not in ("met", "against"):
        return REFUSED
    return base


def review(book, row):
    """One line per clause, in the guide's order: its state, its color, its action and what was recorded."""
    lines = []
    for clause in book.tables["clauses"]:
        checks = book.checks_of(clause["id"])
        position = row["positions"].get(clause["id"], "open")
        state = state_of(checks, row["answers"], position)
        color = book.tables["verdict"][clause["tier"]].get(state)
        sorted_checks = {"yes": [], "no": [], "silent": [], UNREAD: []}
        for check in checks:
            answer = row["answers"].get(check["id"], {})
            sorted_checks[answer.get("answer", UNREAD)].append({"check": check["id"], "quote": answer.get("quote", "")})
        lines.append({"clause": clause["id"], "tier": clause["tier"], "state": state, "color": color,
                      "action": book.tables["actions"][clause["tier"]].get(color), "position": position,
                      "checks": sorted_checks})
    return lines


def overall(book, lines):
    """The worst color on the card, or None while a clause is still unread."""
    if any(line["state"] == UNREAD for line in lines):
        return None
    colors = {line["color"] for line in lines}
    for color in book.tables["overall"]:
        if color in colors:
            return color
    return None


def score(book, lines):
    """How many clauses of each tier are green, out of how many."""
    result = {}
    for tier in book.ids("tiers"):
        own = [line for line in lines if line["tier"] == tier]
        result[tier] = {"green": sum(1 for line in own if line["color"] == "green"), "total": len(own)}
    return result


def tally(book, lines):
    """How many clauses carry each suggested action."""
    return {action: sum(1 for line in lines if line["action"] == action) for action in book.ids("action_names")}


def compare(book, old, new):
    """For every clause, whether it moved between two reviews: better, worse, same, or unknown."""
    rank = {row["id"]: row["rank"] for row in book.tables["states"]}
    before = {line["clause"]: line for line in old}
    moves = []
    for line in new:
        first, second = rank[before[line["clause"]]["state"]], rank[line["state"]]
        if first is None or second is None:
            direction = "unknown"
        elif second > first:
            direction = "better"
        elif second < first:
            direction = "worse"
        else:
            direction = "same"
        moves.append({"clause": line["clause"], "tier": line["tier"], "before": before[line["clause"]]["state"],
                      "after": line["state"], "color_before": before[line["clause"]]["color"],
                      "color_after": line["color"], "direction": direction})
    return moves
