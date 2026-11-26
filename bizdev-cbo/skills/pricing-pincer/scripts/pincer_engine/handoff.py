"""Hand-offs between the three pricing roles, through files and a gate.

The cost role and the value role are blind to each other: each receives a
packet that holds only its own side, and its hand-off is refused if it carries
the other side's fields. Only the evidence role sees both numbers. A role
proposes structure; the gate checks it and the engine does the arithmetic.

The gate also compares every number in a hand-off with the founder's recorded
answers. A number the founder did not state as such was computed, estimated or
invented by the role, so the gate asks for it to be confirmed.

What the gate cannot do: read prose. A number written inside a label or a
challenge is not detected, and a role that ignores its instructions and opens
the venture file itself is not stopped. The separation rests on what each role
is given, and on the shape of what it returns.
"""

from . import calc
from ._core import provenance, state as st
from ._core.money import D, NotANumber, out, plain
from ._core.text import finding, status_of

PACKET = "bizdev-cbo/packet@1"
HANDOFF = "bizdev-cbo/handoff@1"
ROLES = ("cost", "value", "evidence")
SIDES = {"cost": ("profile", "cost"), "value": ("profile", "value"),
         "evidence": ("profile", "evidence", "decision")}
ALLOWED = {
    "cost": {"schema", "role", "components", "not_applicable", "target_margin", "challenges"},
    "value": {"schema", "role", "components", "alternative", "challenges"},
    "evidence": {"schema", "role", "evidence", "wtp", "discounts", "review", "challenges"},
}
FOREIGN = {
    "cost": ("amount_annual", "probability", "damage_annual", "source_type", "alternative",
             "ceiling", "price", "wtp", "evidence", "kind"),
    "value": ("target_margin", "floor", "full_cost", "spread_months", "spread_count",
              "timing", "group", "price", "wtp", "evidence", "gross_margin"),
}
COST_FIELDS = ("id", "group", "label", "amount", "per", "timing", "spread_months", "spread_count",
               "spread_per", "months_included", "gross_margin", "source", "as_of")
VALUE_FIELDS = ("id", "kind", "label", "amount_annual", "probability", "damage_annual",
                "source_type", "source", "as_of")
EVIDENCE_FIELDS = ("id", "type", "price", "supports", "detail", "date")
WTP_FIELDS = ("who", "date", "expected", "too_expensive", "too_cheap", "note")
DISCOUNT_FIELDS = ("customer", "list_price", "actual_price", "reason", "get", "until")
REVIEW_FIELDS = ("id", "holds", "because", "missing")
HOLDS = ("yes", "partly", "no")


def _answers(data, bank, role):
    answers = st.get(data, "pricing.answers", {}) or {}
    sides = SIDES[role]
    picked = []
    for question in bank:
        if question["side"] in sides and question["id"] in answers:
            picked.append({"id": question["id"], "side": question["side"],
                           "question": question["en"], "answer": answers[question["id"]]})
    return picked


def _profile(data):
    venture = dict(st.get(data, "venture", {}) or {})
    return {key: venture[key] for key in sorted(venture)}


def packet(data, tables, bank, role):
    """What one role is allowed to see."""
    if role not in ROLES:
        raise ValueError("unknown role %r" % (role,))
    basis = calc.basis_of(data, tables)
    body = {"schema": PACKET, "role": role, "venture": _profile(data), "basis": basis,
            "answers": _answers(data, bank, role)}
    if role == "cost":
        track = calc.track_of(data, tables)
        body["groups"] = [{"id": gid, "label": group["en"], "prompt": group["prompt_en"]}
                          for gid, group in tables["cost_groups"].items() if track in group["tracks"]]
        body["existing"] = st.get(data, "pricing.cost", {}) or {}
        body["fields"] = list(COST_FIELDS)
    elif role == "value":
        body["basis"] = {key: basis[key] for key in ("unit", "period", "units_per_customer",
                                                     "value_horizon_months") if key in basis}
        body["kinds"] = [{"id": kid, "label": kind["en"], "prompt": kind["prompt_en"],
                          "counted": kind["counted"]} for kid, kind in tables["value_kinds"].items()]
        body["source_types"] = sorted(tables["source_types"])
        body["existing"] = st.get(data, "pricing.value", {}) or {}
        body["fields"] = list(VALUE_FIELDS)
    else:
        span = calc.corridor(data, tables)
        body["corridor"] = {key: out(span[key]) for key in
                            ("full_cost", "floor", "ceiling_claimed", "ceiling_proven", "gap")}
        body["corridor"]["sign"] = span["sign"]
        value = calc.value_picture(data, tables)
        body["value_components"] = [{"id": row["id"], "label": row["label"], "kind": row["kind"],
                                     "source_type": row["source_type"], "proven": row["proven"]}
                                    for row in value["components"]]
        body["candidates"] = st.get(data, "pricing.candidates", []) or []
        body["evidence_types"] = [{"id": tid, "label": kind["en"], "binding": kind["binding"]}
                                  for tid, kind in tables["evidence_types"].items()]
        body["existing"] = {"evidence": st.get(data, "pricing.evidence", []) or [],
                            "wtp": st.get(data, "pricing.wtp", []) or [],
                            "discounts": st.get(data, "pricing.discounts", []) or []}
        body["fields"] = {"evidence": list(EVIDENCE_FIELDS), "wtp": list(WTP_FIELDS),
                          "discounts": list(DISCOUNT_FIELDS), "review": list(REVIEW_FIELDS)}
    return body


def _walk_keys(node):
    if isinstance(node, dict):
        for key, child in node.items():
            yield key
            for inner in _walk_keys(child):
                yield inner
    elif isinstance(node, list):
        for child in node:
            for inner in _walk_keys(child):
                yield inner


def _check_shape(handoff, role):
    found = []
    if not isinstance(handoff, dict) or handoff.get("schema") != HANDOFF:
        return [finding("handoff_schema", "stop")]
    if handoff.get("role") != role:
        return [finding("handoff_wrong_role", "stop", expected=role, got=str(handoff.get("role")))]
    if role in FOREIGN:
        leaked = sorted(set(_walk_keys(handoff)) & set(FOREIGN[role]))
        if leaked:
            return [finding("handoff_blindness", "stop", fields=", ".join(leaked))]
    extra = sorted(set(handoff) - ALLOWED[role])
    if extra:
        found.append(finding("handoff_unknown_field", "stop", fields=", ".join(extra)))
    return found


def _clean(items, fields, what):
    if not isinstance(items, list):
        raise ValueError("%s must be a list" % what)
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("every item in %s must be an object" % what)
        unknown = sorted(set(item) - set(fields))
        if unknown:
            raise ValueError("unknown field in %s: %s" % (what, ", ".join(unknown)))
        cleaned.append({key: item[key] for key in fields if key in item})
    return cleaned


def _clean_review(items, candidates):
    known = {str(candidate.get("id")) for candidate in candidates if isinstance(candidate, dict)}
    cleaned = []
    for item in _clean(items, REVIEW_FIELDS, "review"):
        if str(item.get("id")) not in known:
            raise ValueError("review of a price the founder is not weighing: %s" % (item.get("id"),))
        if item.get("holds") not in HOLDS:
            raise ValueError("holds must be one of: %s" % ", ".join(HOLDS))
        cleaned.append({"id": str(item["id"]), "holds": item["holds"],
                        "because": str(item.get("because", "")), "missing": str(item.get("missing", ""))})
    return cleaned


def _dropped(before, after):
    """Ids that were in the file and are missing from the hand-off. Flagged, never silent."""
    kept = {str(item.get("id")) for item in after}
    return [str(item["id"]) for item in before or []
            if isinstance(item, dict) and item.get("id") and str(item["id"]) not in kept]


def _stops(findings):
    return [item for item in findings if item["severity"] == "stop"]


def _numbers(role, staged):
    """(name, number) for every number a role's hand-off put into the file."""
    pairs = []
    if role == "cost":
        cost = staged.get("cost", {})
        for component in cost.get("components", []):
            pairs.append((component.get("label") or component.get("id") or "?", component.get("amount")))
        if (cost.get("target_margin") or {}).get("value") is not None:
            pairs.append(("target_margin", cost["target_margin"]["value"]))
    elif role == "value":
        for component in staged.get("value", {}).get("components", []):
            name = component.get("label") or component.get("id") or "?"
            for key in ("amount_annual", "probability", "damage_annual"):
                if component.get(key) is not None:
                    pairs.append((name, component[key]))
    else:
        for item in staged.get("evidence", []):
            if item.get("price") is not None:
                pairs.append((item.get("detail") or item.get("id") or "?", item["price"]))
        for entry in staged.get("wtp", []):
            for key in ("expected", "too_expensive", "too_cheap"):
                if entry.get(key) is not None:
                    pairs.append((entry.get("who") or "?", entry[key]))
    return pairs


def unquoted(data, bank, role, staged):
    """Ask about every number the founder did not state as such in a recorded answer."""
    picked = _answers(data, bank, role)
    own = [item for item in picked if item["side"] != "profile" and item["answer"].get("text")]
    if not own:
        return [finding("handoff_no_answers", "ask")]
    texts = [item["answer"].get("text", "") for item in picked]
    found = []
    for name, raw in _numbers(role, staged):
        try:
            number = D(raw)
        except NotANumber:
            continue
        if not provenance.quoted(number, texts):
            found.append(finding("handoff_number_unquoted", "ask", name=str(name), number=plain(number)))
    return found


def intake(data, tables, bank, role, handoff):
    """Gate a role's hand-off. Returns (findings, changed): nothing is merged on a stop."""
    found = _check_shape(handoff, role)
    if status_of(found) == "stop":
        return found, False
    pricing = data.setdefault("pricing", {})
    try:
        challenges = [str(item) for item in handoff.get("challenges", []) or [] if str(item).strip()]
        trial = dict(data)
        if role == "cost":
            components = _clean(handoff.get("components", []) or [], COST_FIELDS, "components")
            cost = dict(pricing.get("cost", {}) or {})
            dropped = _dropped(cost.get("components"), components)
            cost["components"] = components
            cost["not_applicable"] = dict(handoff.get("not_applicable", {}) or {})
            if handoff.get("target_margin") is not None:
                target = handoff["target_margin"]
                D(target.get("value"))
                cost["target_margin"] = {"value": target.get("value"), "source": str(target.get("source", ""))}
            cost["challenges"] = challenges
            trial["pricing"] = dict(pricing, cost=cost)
            stops = _stops(calc.cost_picture(trial, tables)["findings"])
            staged = trial["pricing"]
        elif role == "value":
            components = _clean(handoff.get("components", []) or [], VALUE_FIELDS, "components")
            value = dict(pricing.get("value", {}) or {})
            dropped = _dropped(value.get("components"), components)
            value["components"] = components
            if handoff.get("alternative") is not None:
                value["alternative"] = str(handoff["alternative"])
            value["challenges"] = challenges
            trial["pricing"] = dict(pricing, value=value)
            stops = _stops(calc.value_picture(trial, tables)["findings"])
            staged = trial["pricing"]
        else:
            staged = dict(pricing)
            dropped = []
            for key, fields in (("evidence", EVIDENCE_FIELDS), ("wtp", WTP_FIELDS),
                                ("discounts", DISCOUNT_FIELDS)):
                if handoff.get(key) is not None:
                    cleaned = _clean(handoff[key], fields, key)
                    if key == "evidence":
                        dropped = _dropped(pricing.get("evidence"), cleaned)
                    staged[key] = cleaned
            staged["evidence_review"] = _clean_review(handoff.get("review", []) or [],
                                                      pricing.get("candidates", []) or [])
            staged["evidence_challenges"] = challenges
            trial["pricing"] = staged
            stops = _stops(calc.evidence_view(trial, tables)["findings"]
                           + calc.discounts_check(trial)["findings"])
    except (ValueError, TypeError, AttributeError) as error:
        return found + [finding("handoff_invalid", "stop", detail=str(error))], False
    if stops:
        return found + stops, False
    if dropped:
        found.append(finding("handoff_dropped", "ask", ids=", ".join(dropped)))
    found.extend(unquoted(data, bank, role, staged))
    data["pricing"] = staged
    return found, True
