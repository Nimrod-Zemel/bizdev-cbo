"""Referrals: what one skill found that another skill handles.

A skill never calls another skill. When one of its findings stands on another
skill's ground, it leaves a referral in the venture file: the code of the
finding and, when there is one, what it is about. The super agent reads the
referrals and names the skill for each. A referral is a pointer and a question
for the founder, never a ruling.

A referral is as fresh as the last time its skill wrote the venture file: only
the skill that raised a finding can say it is gone. Until then the file keeps,
beside the referral, which skills have written since. That is how the super
agent knows the founder has already been where the referral points.
"""

KEY = "referrals"


def from_findings(rows, findings):
    """The findings a skill's "refers" table names, as referral items: each once, in the order found."""
    wanted = {row["code"]: row for row in rows}
    items = []
    for entry in findings:
        row = wanted.get(entry["code"])
        if row is None:
            continue
        item = {"code": entry["code"]}
        if "about" in row:
            item["about"] = entry["params"][row["about"]]
        if item not in items:
            items.append(item)
    return items


def record(data, skill, items, today):
    """A skill has written the venture file: replace what it refers onward, and note the visit on the rest.

    A skill with nothing to refer leaves nothing of its own behind. What the other skills referred stays,
    and each of those keeps that this skill has written since.
    """
    kept = data.setdefault(KEY, {})
    kept.pop(skill, None)
    for entry in kept.values():
        if skill not in entry.setdefault("since", []):
            entry["since"].append(skill)
    if items:
        kept[skill] = {"at": today, "items": items, "since": []}
    if not kept:
        del data[KEY]
    return data


def held(data):
    """Every referral in the venture file as (skill, date, skills that wrote since, item), the skills in order."""
    return [(skill, entry["at"], entry.get("since", []), item) for skill, entry in sorted(data.get(KEY, {}).items())
            for item in entry["items"]]


def flaw(node):
    """What is wrong with the referrals of a venture file, as a sentence, or None when they can be read."""
    if node is None:
        return None
    if not isinstance(node, dict):
        return "%r must be an object" % KEY
    for skill, entry in sorted(node.items()):
        if not isinstance(entry, dict) or not isinstance(entry.get("at"), str) or not isinstance(entry.get("items"), list):
            return "the referrals of %s must hold a date and a list" % skill
        since = entry.get("since", [])
        if not isinstance(since, list) or not all(isinstance(name, str) for name in since):
            return "the referrals of %s must list the skills that wrote since by name" % skill
        for item in entry["items"]:
            if not isinstance(item, dict) or not isinstance(item.get("code"), str):
                return "a referral of %s has no code" % skill
    return None
