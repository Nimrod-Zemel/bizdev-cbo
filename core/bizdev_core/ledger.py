"""Records in the venture file: leads, conversations, the effort log and a skill's own lists.

Every skill that meets a customer writes to the same three lists, so a lead
entered once is known to all of them. What a record may hold is written in a
table, the record spec. This module checks a record against its spec, files
it, and sums what was filed. It decides nothing about a lead.
"""

from . import state as st
from .money import D, NotANumber, ZERO

SHAPES = ("list", "single", "map")
KINDS = ("choice", "choices", "date", "number", "scale", "ref", "list", "flag")
SIXTY = D(60)
_YES, _NO = ("yes", "true"), ("no", "false")


def ids(table):
    """The ids of a table, whether it is a list of rows or a mapping."""
    if isinstance(table, dict):
        return list(table)
    return [entry["id"] for entry in table]


def item(table, item_id):
    """One row of a table, by its id."""
    if isinstance(table, dict):
        if item_id in table:
            return table[item_id]
    else:
        for entry in table:
            if entry["id"] == item_id:
                return entry
    raise st.StateError("unknown id %r" % (item_id,))


def parse(pairs):
    """Turn name=value arguments into a mapping. A value may hold an equals sign."""
    values = {}
    for pair in pairs:
        name, separator, raw = pair.partition("=")
        if not separator or not name:
            raise st.StateError("a field is written name=value, got %r" % (pair,))
        values[name] = raw
    return values


def _split(text):
    return [part.strip() for part in text.split(",") if part.strip()]


def _value(name, rule, raw, vocab, data):
    text = raw.strip()
    if "choice" in rule:
        allowed = ids(vocab[rule["choice"]])
        if text not in allowed:
            raise st.StateError("%s must be one of: %s" % (name, ", ".join(allowed)))
        return text
    if "choices" in rule:
        allowed = ids(vocab[rule["choices"]])
        picked = _split(text)
        if any(entry not in allowed for entry in picked):
            raise st.StateError("%s takes any of: %s" % (name, ", ".join(allowed)))
        return picked
    if rule.get("date"):
        if not st.is_date(text):
            raise st.StateError("%s is a date, written YYYY-MM-DD" % name)
        return text
    if rule.get("number"):
        try:
            number = D(text)
        except NotANumber:
            number = None
        if number is None or number < ZERO:
            raise st.StateError("%s is a number, zero or more" % name)
        return number
    if "scale" in rule:
        low, high = rule["scale"]
        if not text.isdigit() or not low <= int(text) <= high:
            raise st.StateError("%s is a whole number from %d to %d" % (name, low, high))
        return int(text)
    if "ref" in rule:
        if text not in [record.get("id") for record in data.get(rule["ref"], [])]:
            raise st.StateError("%s names a record that does not exist: %s" % (name, text))
        return text
    if rule.get("list"):
        return _split(text)
    if rule.get("flag"):
        if text.lower() in _YES:
            return True
        if text.lower() in _NO:
            return False
        raise st.StateError("%s is yes or no" % name)
    return text


def clean(spec, values, vocab, data, partial=False):
    """Check values against a record spec and return them in the form they are stored in."""
    fields = spec["fields"]
    unknown = sorted(set(values) - set(fields))
    if unknown:
        raise st.StateError("unknown field: %s. The fields are: %s" % (", ".join(unknown), ", ".join(fields)))
    record = {}
    for name, rule in fields.items():
        if name in values:
            record[name] = _value(name, rule, values[name], vocab, data)
        if rule.get("required") and not partial and record.get(name) in (None, "", []):
            raise st.StateError("%s is required" % name)
    return record


def clean_map(spec, values, vocab):
    """Check a mapping of key=value where both sides come from tables."""
    keys, allowed = ids(vocab[spec["keys"]]), ids(vocab[spec["values"]])
    for key, value in values.items():
        if key not in keys:
            raise st.StateError("unknown key %r. The keys are: %s" % (key, ", ".join(keys)))
        if value not in allowed:
            raise st.StateError("%s must be one of: %s" % (key, ", ".join(allowed)))
    return dict(values)


def place(spec, lead=None):
    """Where a record spec keeps its records. A path may hold {lead}."""
    path = spec["path"]
    if "{lead}" in path:
        if not lead:
            raise st.StateError("this record belongs to a lead: give --lead")
        path = path.replace("{lead}", lead)
    return path


def rows_at(data, path):
    """The list at a dotted path, created when it is first needed."""
    rows = st.get(data, path)
    if rows is None:
        rows = []
        st.put(data, path, rows)
    if not isinstance(rows, list):
        raise st.StateError("%r must be a list" % path)
    return rows


def node_at(data, path):
    """The object at a dotted path, created when it is first needed."""
    node = st.get(data, path)
    if node is None:
        node = {}
        st.put(data, path, node)
    if not isinstance(node, dict):
        raise st.StateError("%r must be an object" % path)
    return node


def find(rows, record_id):
    for record in rows:
        if record.get("id") == record_id:
            return record
    raise st.StateError("no record with the id %r" % (record_id,))


def add(rows, prefix, record, today):
    """File a new record under the next free id."""
    filed = {"id": st.next_id(rows, prefix)}
    filed.update(record)
    filed["created"] = today
    rows.append(filed)
    return filed


def change(record, changes, today):
    record.update(changes)
    record["updated"] = today
    return record


# Leads.

def stage_ids(shared):
    return ids(shared["stages"])


def new_lead(data, shared, record, today):
    """A lead starts at the first stage, and its path through the stages is kept."""
    lead = add(st.records(data, "leads"), shared["records"]["lead"]["prefix"], record, today)
    first = stage_ids(shared)[0]
    lead["stage"] = first
    lead["history"] = [{"stage": first, "date": today}]
    return lead


def lead_of(data, lead_id):
    return find(data.get("leads", []), lead_id)


def move(lead, shared, stage, today, basis=None):
    """Put a lead in a stage. A deal names what it rests on. Moving a stopped lead reopens it."""
    if stage not in stage_ids(shared):
        raise st.StateError("stage must be one of: %s" % ", ".join(stage_ids(shared)))
    if basis is not None and basis not in ids(shared["deal_bases"]):
        raise st.StateError("basis must be one of: %s" % ", ".join(ids(shared["deal_bases"])))
    lead["stage"] = stage
    lead.setdefault("history", []).append({"stage": stage, "date": today})
    lead.pop("stopped", None)
    if basis is not None:
        lead["deal_basis"] = basis
    return lead


def set_next(lead, text, due):
    """The next step of a lead: what, and by which date."""
    if not text.strip():
        raise st.StateError("a next step says what will be done")
    if not st.is_date(due):
        raise st.StateError("a next step has a date, written YYYY-MM-DD")
    lead["next_step"] = {"text": text.strip(), "due": due}
    return lead


def stop(lead, shared, kind, reason, today, revisit=None, note=None):
    """The founder released or deferred a lead. The reason is kept: it feeds the funnel's "why not"."""
    if kind not in ids(shared["stop_kinds"]):
        raise st.StateError("kind must be one of: %s" % ", ".join(ids(shared["stop_kinds"])))
    if reason not in ids(shared["stop_reasons"]):
        raise st.StateError("reason must be one of: %s" % ", ".join(ids(shared["stop_reasons"])))
    if revisit is not None and not st.is_date(revisit):
        raise st.StateError("the date to come back is written YYYY-MM-DD")
    lead["stopped"] = {"kind": kind, "reason": reason, "date": today, "at_stage": lead["stage"]}
    if revisit is not None:
        lead["stopped"]["revisit"] = revisit
    if note:
        lead["stopped"]["note"] = note
    lead.pop("next_step", None)
    return lead


def phase_of(shared, stage):
    return item(shared["stages"], stage)["phase"]


def is_open(lead, shared):
    """A lead is open while the founder has not stopped it and the sale is not behind it."""
    return "stopped" not in lead and phase_of(shared, lead["stage"]) != "post"


def furthest(lead, shared):
    """The furthest stage a lead ever reached, as a position in the list of stages."""
    order = stage_ids(shared)
    return max(order.index(step["stage"]) for step in lead["history"])


def path_of(lead):
    """The stages a lead went through, in order, without immediate repeats."""
    path = []
    for step in lead["history"]:
        if not path or path[-1] != step["stage"]:
            path.append(step["stage"])
    return path


def deal_counts(lead, shared):
    """True when a lead reached a deal that rests on a signature or a payment."""
    reached = furthest(lead, shared) >= stage_ids(shared).index("deal")
    basis = lead.get("deal_basis")
    return reached and basis is not None and item(shared["deal_bases"], basis)["counts"]


def lead_view(data, shared, lead, today):
    """A lead with the facts the rule tables ask about."""
    talks = [talk for talk in data.get("conversations", []) if talk.get("lead") == lead["id"]]
    acts = [act for act in data.get("actions", []) if act.get("lead") == lead["id"]]
    due = st.get(lead, "next_step.due")
    view = dict(lead)
    view.update(
        open=is_open(lead, shared),
        phase=phase_of(shared, lead["stage"]),
        days_in_stage=st.days_between(lead["history"][-1]["date"], today),
        has_next=due is not None,
        overdue=due is not None and due < today,
        conversations=len(talks),
        actions=len(acts),
        signs=sorted({sign for talk in talks for sign in talk.get("signs", [])}),
        deal_counts=deal_counts(lead, shared))
    if lead.get("beyond"):
        view["beyond_name"] = item(shared["beyond"], lead["beyond"])
    return view


# Conversations and the effort log.

def new_conversation(data, shared, record, today):
    """File a conversation. Channel and source default to the lead's."""
    if record.get("lead"):
        lead = lead_of(data, record["lead"])
        for name in ("channel", "source"):
            record.setdefault(name, lead[name])
    return add(st.records(data, "conversations"), shared["records"]["conversation"]["prefix"], record, today)


def new_action(data, shared, record, today):
    """File one action in the effort log. With a lead, the stage and phase are the lead's at that moment."""
    if record.get("lead"):
        lead = lead_of(data, record["lead"])
        record["stage"] = lead["stage"]
        record["phase"] = phase_of(shared, lead["stage"])
    return add(st.records(data, "actions"), shared["records"]["action"]["prefix"], record, today)


def _group(data, action, by):
    if by == "channel":
        lead_id = action.get("lead")
        return lead_of(data, lead_id)["channel"] if lead_id else None
    return action.get(by)


def effort(data, by):
    """The effort log summed by one field: count, minutes and money, largest first."""
    if by not in ("phase", "stage", "lead", "kind", "channel", "who"):
        raise st.StateError("effort is summed by phase, stage, lead, kind, channel or who")
    groups = {}
    for action in data.get("actions", []):
        key = _group(data, action, by)
        group = groups.setdefault(key, {"key": key, "count": 0, "minutes": ZERO, "cost": ZERO, "unmeasured": 0})
        group["count"] += 1
        if action.get("minutes") is None:
            group["unmeasured"] += 1
        else:
            group["minutes"] += D(action["minutes"])
        group["cost"] += D(action.get("cost") or 0)
    return sorted(groups.values(), key=lambda group: (-group["minutes"], -group["count"], str(group["key"])))


def spend(data, lead_ids, hour_cost=None):
    """What a set of leads took: minutes, money paid out, and both as money when an hour has a price."""
    minutes, cost = ZERO, ZERO
    for action in data.get("actions", []):
        if action.get("lead") in lead_ids:
            minutes += D(action.get("minutes") or 0)
            cost += D(action.get("cost") or 0)
    total = None if hour_cost is None else cost + minutes / SIXTY * D(hour_cost)
    return {"minutes": minutes, "cost": cost, "total": total}


def reached(data, shared):
    """For every stage in order: how many leads ever got that far, and how many stopped there."""
    order = stage_ids(shared)
    leads = data.get("leads", [])
    rows = []
    for index, stage in enumerate(order):
        stopped = [lead for lead in leads if "stopped" in lead and lead["stopped"]["at_stage"] == stage]
        rows.append({"stage": stage,
                     "reached": sum(1 for lead in leads if furthest(lead, shared) >= index),
                     "now": sum(1 for lead in leads if lead["stage"] == stage and "stopped" not in lead),
                     "stopped": len(stopped),
                     "reasons": _count(lead["stopped"]["reason"] for lead in stopped)})
    return rows


def _count(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def paths(data, shared):
    """The stage paths of the leads that became a deal, with how many leads took each path."""
    counts = {}
    for lead in data.get("leads", []):
        if deal_counts(lead, shared):
            key = tuple(path_of(lead))
            counts[key] = counts.get(key, 0) + 1
    return [{"path": list(key), "deals": count}
            for key, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))]


def problems(specs, vocab, name):
    """What is wrong with a table of record specs, as sentences."""
    found = []
    for spec_id, spec in specs.items():
        label = "record %s in %s" % (spec_id, name)
        if spec.get("shape") not in SHAPES or not spec.get("path"):
            found.append("%s has no shape or no path" % label)
            continue
        if spec["shape"] == "map":
            if any(spec.get(key) not in vocab for key in ("keys", "values")):
                found.append("%s points at a table that does not exist" % label)
            continue
        if spec["shape"] == "list" and not spec.get("prefix"):
            found.append("%s has no id prefix" % label)
        if not spec.get("fields"):
            found.append("%s has no fields" % label)
        if spec.get("stdin") and spec["stdin"] not in spec.get("fields", {}):
            found.append("%s reads a field from standard input that it does not have" % label)
        for field, rule in spec.get("fields", {}).items():
            unknown = sorted(set(rule) - set(KINDS) - {"required"})
            if unknown:
                found.append("%s field %s has an unknown rule: %s" % (label, field, ", ".join(unknown)))
            for key in ("choice", "choices"):
                if key in rule and rule[key] not in vocab:
                    found.append("%s field %s points at a table that does not exist" % (label, field))
    return found
