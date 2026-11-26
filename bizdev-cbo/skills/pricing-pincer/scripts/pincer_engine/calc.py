"""The pincer arithmetic: floor from full cost, ceiling from customer value.

The engine computes and checks consistency. It never proposes a price: where
the answer depends on competitors, leverage and the customer's sensitivity,
it shows the picture and the founder decides.

Every conversion multiplies first and divides once, so that whole numbers
stay whole (42,000 a year over 4 units is 875 a month, not 874.99).
"""

from ._core import state as st
from ._core.money import D, ONE, TWELVE, ZERO, NotANumber, plain, positive
from ._core.text import finding, status_of

PER = ("customer", "unit", "program")
TIMING = ("monthly", "once")
UNITS = ("customer", "unit")
PERIODS = ("month", "once")


def track_of(data, tables):
    model = st.get(data, "venture.business_model")
    return tables["business_models"].get(model, {}).get("track", "software")


def basis_of(data, tables):
    """The pricing basis: what one price buys (unit) and how often it is paid (period)."""
    model = st.get(data, "venture.business_model")
    defaults = tables["business_models"].get(model, {})
    basis = dict(st.get(data, "pricing.basis", {}) or {})
    basis.setdefault("unit", defaults.get("unit", "customer"))
    basis.setdefault("period", defaults.get("period", "month"))
    return basis


def _ident(item, fallback="label"):
    """(id, name): the id the file uses and the name a person reads."""
    cid = item.get("id") or item.get(fallback) or "?"
    return str(cid), str(item.get(fallback) or cid)


def _label_key(text):
    return " ".join(str(text or "").lower().split())


def _basis_findings(basis, track):
    found = []
    if basis["unit"] not in UNITS or basis["period"] not in PERIODS:
        found.append(finding("basis_invalid", "stop"))
    if "units_per_customer" in basis and positive(basis["units_per_customer"]) is None:
        found.append(finding("units_per_customer_invalid", "stop"))
    if track == "hardware":
        if positive(basis.get("lifetime_months")) is None:
            found.append(finding("basis_need_lifetime", "ask"))
        elif not str(basis.get("lifetime_source", "")).strip():
            found.append(finding("lifetime_no_source", "ask"))
    return found


def normalize_cost(component, basis):
    """Convert one cost component to the pricing basis.

    Returns (amount, formula, findings). The amount is None when a fact is
    missing; the finding then says which one to ask the founder for.
    """
    cid, name = _ident(component)
    try:
        amount = D(component.get("amount"))
    except NotANumber:
        return None, "", [finding("cost_amount_invalid", "stop", id=cid, name=name)]
    if amount < ZERO:
        return None, "", [finding("cost_amount_negative", "stop", id=cid, name=name)]
    per = component.get("per", "customer")
    timing = component.get("timing", "monthly")
    if per not in PER or timing not in TIMING:
        return None, "", [finding("cost_shape_invalid", "stop", id=cid, name=name)]
    times, over, parts = ONE, ONE, [plain(amount)]
    own_unit = per
    if per == "program":
        count = positive(component.get("spread_count"))
        own_unit = component.get("spread_per")
        if count is None or own_unit not in UNITS:
            return None, "", [finding("need_spread_count", "ask", id=cid, name=name)]
        over *= count
        parts.append("/ %s" % plain(count))
    if own_unit != basis["unit"]:
        units_per_customer = positive(basis.get("units_per_customer"))
        if units_per_customer is None:
            return None, "", [finding("need_units_per_customer", "ask", id=cid, name=name)]
        if own_unit == "unit":
            times *= units_per_customer
            parts.append("x %s" % plain(units_per_customer))
        else:
            over *= units_per_customer
            parts.append("/ %s" % plain(units_per_customer))
    if timing == "once" and basis["period"] == "month":
        months = positive(component.get("spread_months"))
        if months is None:
            key = "lifetime_months" if own_unit == "unit" else "engagement_months"
            months = positive(basis.get(key))
            if months is None:
                return None, "", [finding("need_" + key, "ask", id=cid, name=name)]
        over *= months
        parts.append("/ %s" % plain(months))
    elif timing == "monthly" and basis["period"] == "once":
        months = positive(component.get("months_included"))
        if months is None:
            return None, "", [finding("need_months_included", "ask", id=cid, name=name)]
        times *= months
        parts.append("x %s" % plain(months))
    return amount * times / over, " ".join(parts), []


def cost_picture(data, tables):
    """The lower arm: the full cost picture, component by component, and the floor."""
    cost = st.get(data, "pricing.cost", {}) or {}
    components = cost.get("components", []) or []
    groups = tables["cost_groups"]
    track = track_of(data, tables)
    basis = basis_of(data, tables)
    found = _basis_findings(basis, track)
    rows, by_group, seen = [], {}, {}
    total = delivery = ZERO
    complete = not any(item["severity"] == "stop" for item in found)
    for component in components:
        cid, name = _ident(component)
        group = component.get("group")
        if group not in groups:
            found.append(finding("cost_group_unknown", "stop", id=cid, name=name, group=str(group)))
            complete = False
            continue
        if complete:
            amount, formula, extra = normalize_cost(component, basis)
        else:
            amount, formula, extra = None, "", []
        found.extend(extra)
        if not str(component.get("source", "")).strip():
            found.append(finding("cost_no_source", "ask", id=cid, name=name))
        if not st.is_date(component.get("as_of")):
            found.append(finding("cost_no_date", "ask", id=cid, name=name))
        key = _label_key(component.get("label"))
        if key and key in seen:
            found.append(finding("cost_duplicate", "ask", id=cid, name=name,
                                 other=seen[key][0], other_name=seen[key][1]))
        elif key:
            seen[key] = (cid, name)
        in_margin = bool(component.get("gross_margin", groups[group]["gross_margin"]))
        rows.append({"id": cid, "group": group, "label": component.get("label", ""),
                     "amount": amount, "formula": formula, "gross_margin": in_margin,
                     "source": component.get("source", "")})
        if amount is None:
            complete = False
            continue
        total += amount
        by_group[group] = by_group.get(group, ZERO) + amount
        if in_margin:
            delivery += amount
    if not components:
        found.append(finding("cost_empty", "ask"))
        complete = False
    skipped = cost.get("not_applicable", {}) or {}
    counted = {row["group"] for row in rows}
    for group_id, group in groups.items():
        if group_id == "other" or track not in group["tracks"]:
            continue
        if group_id not in counted and group_id not in skipped:
            found.append(finding("cost_group_not_counted", "ask", group=group_id))
    margin = None
    target = cost.get("target_margin", {}) or {}
    if target.get("value") is None:
        found.append(finding("need_target_margin", "ask"))
    else:
        try:
            margin = D(target["value"])
        except NotANumber:
            margin = None
        if margin is None or not (ZERO <= margin < ONE):
            found.append(finding("target_margin_invalid", "stop"))
            margin = None
        elif not str(target.get("source", "")).strip():
            found.append(finding("target_margin_no_source", "ask"))
    floor = total / (ONE - margin) if (complete and margin is not None) else None
    return {"basis": basis, "track": track, "components": rows, "by_group": by_group,
            "full_cost": total if complete else None, "counted_cost": total,
            "delivery_cost": delivery if complete else None, "target_margin": margin,
            "floor": floor, "complete": complete, "findings": found,
            "challenges": cost.get("challenges", []) or []}


def _value_scale(basis):
    """(times, over): annual value per customer converted to the pricing basis."""
    times, over = ONE, TWELVE
    if basis["unit"] == "unit":
        units_per_customer = positive(basis.get("units_per_customer"))
        if units_per_customer is None:
            return None, [finding("need_units_per_customer_value", "ask")]
        over *= units_per_customer
    if basis["period"] == "once":
        horizon = positive(basis.get("value_horizon_months")) or positive(basis.get("lifetime_months"))
        if horizon is None:
            return None, [finding("need_value_horizon", "ask")]
        times *= horizon
    return (times, over), []


def value_picture(data, tables):
    """The upper arm: the customer's economic value against their next best alternative."""
    value = st.get(data, "pricing.value", {}) or {}
    components = value.get("components", []) or []
    kinds = tables["value_kinds"]
    sources = tables["source_types"]
    basis = basis_of(data, tables)
    found, rows = [], []
    claimed = proven = supported = ZERO
    complete = True
    counted_any = False
    if basis["unit"] not in UNITS or basis["period"] not in PERIODS:
        found.append(finding("basis_invalid", "stop"))
        complete = False
    if not str(value.get("alternative", "")).strip():
        found.append(finding("need_alternative", "ask"))
    for component in components:
        cid, name = _ident(component)
        kind = component.get("kind")
        if kind not in kinds:
            found.append(finding("value_kind_unknown", "stop", id=cid, name=name, kind=str(kind)))
            complete = False
            continue
        row = {"id": cid, "kind": kind, "label": component.get("label", ""), "counted": False,
               "annual": None, "formula": "", "source_type": component.get("source_type"),
               "source": component.get("source", ""), "proven": False}
        rows.append(row)
        if not kinds[kind]["counted"]:
            if component.get("amount_annual") is not None:
                found.append(finding("strategic_not_counted", "note", id=cid, name=name))
            continue
        try:
            if kind == "risk_reduction" and component.get("amount_annual") is None:
                probability = D(component.get("probability"))
                damage = D(component.get("damage_annual"))
                if not (ZERO < probability <= ONE) or damage < ZERO:
                    raise NotANumber("risk")
                annual = probability * damage
                row["formula"] = "%s x %s" % (plain(probability), plain(damage))
                row.update(probability=probability, damage=damage)
            else:
                annual = D(component.get("amount_annual"))
                if annual < ZERO:
                    raise NotANumber("negative")
                row["formula"] = plain(annual)
        except NotANumber:
            found.append(finding("value_amount_invalid", "stop", id=cid, name=name))
            complete = False
            continue
        source_type = component.get("source_type")
        if source_type not in sources:
            found.append(finding("value_no_source_type", "ask", id=cid, name=name))
            source_type = "founder_estimate"
            row["source_type"] = source_type
        if not str(component.get("source", "")).strip():
            found.append(finding("value_no_source", "ask", id=cid, name=name))
        if not st.is_date(component.get("as_of")):
            found.append(finding("value_no_date", "ask", id=cid, name=name))
        row.update(counted=True, annual=annual, proven=bool(sources[source_type]["proven"]))
        counted_any = True
        claimed += annual
        if sources[source_type]["proven"]:
            proven += annual
        elif source_type == "third_party":
            supported += annual
    if not counted_any:
        found.append(finding("value_empty", "ask"))
        complete = False
    scale = None
    if complete:
        scale, extra = _value_scale(basis)
        found.extend(extra)
    ready = complete and scale is not None
    return {"basis": basis, "components": rows, "alternative": value.get("alternative", ""),
            "annual_claimed": claimed, "annual_proven": proven, "annual_supported": supported,
            "ceiling_claimed": claimed * scale[0] / scale[1] if ready else None,
            "ceiling_proven": proven * scale[0] / scale[1] if ready else None,
            "complete": ready, "findings": found,
            "challenges": value.get("challenges", []) or []}


def corridor(data, tables):
    """Floor against ceiling. A negative corridor stops the skill: no price is discussed."""
    cost = cost_picture(data, tables)
    value = value_picture(data, tables)
    found = []
    result = {"basis": cost["basis"], "full_cost": cost["full_cost"], "floor": cost["floor"],
              "target_margin": cost["target_margin"], "ceiling_claimed": value["ceiling_claimed"],
              "ceiling_proven": value["ceiling_proven"], "sign": None, "gap": None,
              "below_cost": None, "diagnosis": [], "cost_status": status_of(cost["findings"]),
              "value_status": status_of(value["findings"])}
    stops = []
    for item in cost["findings"] + value["findings"]:
        if item["severity"] == "stop" and item not in stops:
            stops.append(item)
    if stops:
        found.extend(stops)
    elif cost["floor"] is None or value["ceiling_claimed"] is None:
        found.append(finding("corridor_incomplete", "ask"))
    else:
        floor, ceiling = cost["floor"], value["ceiling_claimed"]
        result["gap"] = ceiling - floor
        if ceiling < floor:
            result["sign"] = "negative"
            result["diagnosis"] = list(tables["diagnosis"])
            result["below_cost"] = bool(ceiling < cost["full_cost"])
            found.append(finding("negative_corridor_below_cost" if result["below_cost"]
                                 else "negative_corridor", "stop"))
        else:
            result["sign"] = "positive"
            result["below_cost"] = False
            if value["ceiling_proven"] < floor:
                found.append(finding("corridor_unproven", "ask"))
    result["findings"] = found
    result["status"] = status_of(found)
    return result


def wtp_band(data):
    """What customers said about price, in numbers. A summary, not a rule."""
    entries = st.get(data, "pricing.wtp", []) or []
    expected, too_expensive, too_cheap, found = [], [], [], []
    for entry in entries:
        for key, bucket in (("expected", expected), ("too_expensive", too_expensive), ("too_cheap", too_cheap)):
            if entry.get(key) is None:
                continue
            number = positive(entry.get(key))
            if number is None:
                found.append(finding("wtp_number_invalid", "ask", who=str(entry.get("who", "?"))))
            else:
                bucket.append(number)
    expected.sort()
    median = None
    if expected:
        middle = len(expected) // 2
        median = expected[middle] if len(expected) % 2 else (expected[middle - 1] + expected[middle]) / 2
    low = max(too_cheap) if too_cheap else None
    high = min(too_expensive) if too_expensive else None
    inverted = low is not None and high is not None and low >= high
    if inverted:
        found.append(finding("wtp_band_inverted", "ask"))
    return {"conversations": len(entries), "expected_low": expected[0] if expected else None,
            "expected_high": expected[-1] if expected else None, "expected_median": median,
            "too_cheap_max": low, "too_expensive_min": high, "inverted": inverted,
            "findings": found, "status": status_of(found)}


def evidence_view(data, tables):
    """Which proofs exist, what they support, and the highest price already signed or paid."""
    items = st.get(data, "pricing.evidence", []) or []
    types = tables["evidence_types"]
    value = value_picture(data, tables)
    known = {row["id"] for row in value["components"]}
    found, rows, by_component = [], [], {}
    highest = None
    for item in items:
        eid, name = _ident(item, "detail")
        kind = item.get("type")
        if kind not in types:
            found.append(finding("evidence_type_unknown", "stop", id=eid, name=name, type=str(kind)))
            continue
        price = None
        if item.get("price") is not None:
            price = positive(item.get("price"))
            if price is None:
                found.append(finding("evidence_price_invalid", "ask", id=eid, name=name))
        binding = bool(types[kind]["binding"])
        if binding and price is not None and (highest is None or price > highest):
            highest = price
        if binding and price is None:
            found.append(finding("evidence_binding_no_price", "ask", id=eid, name=name))
        if not st.is_date(item.get("date")):
            found.append(finding("evidence_no_date", "ask", id=eid, name=name))
        supports = [str(target) for target in item.get("supports", []) or []]
        for target in supports:
            if target in known:
                by_component.setdefault(target, []).append(eid)
            else:
                found.append(finding("evidence_supports_unknown", "ask", id=eid, name=name, target=target))
        rows.append({"id": eid, "type": kind, "binding": binding, "price": price,
                     "supports": supports, "detail": item.get("detail", "")})
    without = [row["id"] for row in value["components"]
               if row["counted"] and not row["proven"] and row["id"] not in by_component]
    return {"items": rows, "by_component": by_component, "highest_agreed_price": highest,
            "components_without_evidence": without, "findings": found, "status": status_of(found),
            "review": st.get(data, "pricing.evidence_review", []) or []}


def roi_table(data, tables, prices=None):
    """For each price the founder is weighing: what stays with the customer and with the venture."""
    span = corridor(data, tables)
    found = list(span["findings"])
    if span["status"] == "stop" or span["sign"] is None:
        return {"status": status_of(found), "rows": [], "findings": found, "corridor": span}
    candidates = []
    if prices:
        for index, price in enumerate(prices):
            candidates.append({"id": "p%d" % (index + 1), "label": "", "price": price})
    else:
        candidates = st.get(data, "pricing.candidates", []) or []
    if not candidates:
        found.append(finding("need_candidates", "ask"))
    cost = cost_picture(data, tables)
    band = wtp_band(data)
    proofs = evidence_view(data, tables)
    full_cost, floor = span["full_cost"], span["floor"]
    claimed, proven = span["ceiling_claimed"], span["ceiling_proven"]
    highest = proofs["highest_agreed_price"]
    rows = []
    for candidate in candidates:
        cid, name = _ident(candidate)
        price = positive(candidate.get("price"))
        if price is None:
            found.append(finding("candidate_price_invalid", "stop", id=cid, name=name))
            continue
        if price < full_cost:
            position = "below_cost"
        elif price < floor:
            position = "below_floor"
        elif price > claimed:
            position = "above_ceiling"
        else:
            position = "in_corridor"
        rows.append({
            "id": cid, "label": candidate.get("label", ""), "price": price, "position": position,
            "customer_keeps": claimed - price, "customer_multiple": claimed / price,
            "share_captured": price / claimed if claimed > ZERO else None,
            "customer_keeps_proven": proven - price,
            "customer_multiple_proven": proven / price,
            "above_proven_value": bool(price > proven),
            "margin_on_full_cost": (price - full_cost) / price,
            "gross_margin_delivery": (price - cost["delivery_cost"]) / price,
            "agreed_in_writing": bool(highest is not None and highest >= price),
            "gap_to_agreed": (price - highest) if (highest is not None and price > highest) else None,
            "above_too_expensive": bool(band["too_expensive_min"] is not None
                                        and price >= band["too_expensive_min"]),
            "below_too_cheap": bool(band["too_cheap_max"] is not None and price <= band["too_cheap_max"])})
    return {"status": status_of(found), "rows": rows, "findings": found, "corridor": span,
            "wtp": band, "highest_agreed_price": highest}


def pilot_cash(data, tables, months, units):
    """Cash the pilot takes while it runs, line by line.

    One-time costs count in full and monthly costs for the pilot's months.
    Left out: program-level costs (this pilot does not cause them), costs paid
    at the end of the product's life, and whatever the founder excluded
    because it is already paid or already inside the monthly burn.
    """
    components = st.get(data, "pricing.cost.components", []) or []
    excluded = {str(item) for item in st.get(data, "pricing.pilot.exclude", []) or []}
    groups = tables["cost_groups"]
    lines, total = [], ZERO
    for component in components:
        cid, name = _ident(component)
        per, timing = component.get("per", "customer"), component.get("timing", "monthly")
        line = {"id": cid, "label": name, "cash": None, "left_out": None}
        lines.append(line)
        if cid in excluded:
            line["left_out"] = "excluded"
        elif per == "program":
            line["left_out"] = "program"
        elif timing == "once" and groups.get(component.get("group"), {}).get("deferred"):
            line["left_out"] = "deferred"
        else:
            cash = D(component.get("amount"))
            if per == "unit":
                cash = cash * units
            if timing == "monthly":
                cash = cash * months
            line["cash"] = cash
            total += cash
    unknown = sorted(excluded - {line["id"] for line in lines})
    return lines, total, unknown


def pilot_check(data, tables):
    """A pilot is priced from list price. Below cost, it needs a named return and runway."""
    pilot = st.get(data, "pricing.pilot", {}) or {}
    if not pilot:
        return {"status": "ask", "findings": [finding("need_pilot", "ask")]}
    found = []
    cost = cost_picture(data, tables)
    basis = cost["basis"]
    list_price, price = positive(pilot.get("list_price")), None
    try:
        price = D(pilot.get("pilot_price"))
        if price < ZERO:
            raise NotANumber("negative")
    except NotANumber:
        found.append(finding("pilot_price_invalid", "stop"))
    months = positive(pilot.get("months"))
    if months is None:
        found.append(finding("need_pilot_months", "ask"))
    units = positive(pilot.get("units", basis.get("units_per_customer", 1)))
    if units is None:
        found.append(finding("pilot_units_invalid", "stop"))
    if cost["full_cost"] is None:
        found.append(finding("pilot_needs_cost", "ask"))
    result = {"basis": basis, "list_price": list_price, "pilot_price": price, "months": months,
              "units": units, "discount": None, "kind": None, "cash_lines": [], "cash_cost": None,
              "revenue": None, "net_cost": None, "runway_before": None, "runway_after": None,
              "months_consumed": None, "conditions": {}}
    if price is not None and list_price is not None:
        result["discount"] = (list_price - price) / list_price
    if price is None or months is None or units is None or cost["full_cost"] is None:
        result["findings"] = found
        result["status"] = status_of(found)
        return result
    lines, cash_cost, unknown = pilot_cash(data, tables, months, units)
    if unknown:
        found.append(finding("pilot_exclude_unknown", "ask", ids=", ".join(unknown)))
    count = units if basis["unit"] == "unit" else ONE
    periods = months if basis["period"] == "month" else ONE
    revenue = price * count * periods
    net_cost = cash_cost - revenue if cash_cost > revenue else ZERO
    result.update(cash_lines=lines, cash_cost=cash_cost, revenue=revenue, net_cost=net_cost)
    if price == ZERO:
        result["kind"] = "free"
    elif price < cost["full_cost"]:
        result["kind"] = "below_cost"
    else:
        result["kind"] = "paid"
    found.append(finding("pilot_" + result["kind"], "note"))
    below = result["kind"] != "paid"
    cash, burn = positive(pilot.get("cash_on_hand")), positive(pilot.get("monthly_burn"))
    runway_ok = None
    if cash is not None and burn is not None:
        result["runway_before"] = cash / burn
        result["runway_after"] = (cash - net_cost) / burn
        result["months_consumed"] = net_cost / burn
        runway_ok = bool(result["runway_after"] >= months)
        if not runway_ok:
            found.append(finding("pilot_runway_short", "ask"))
    elif below:
        found.append(finding("need_cash_and_burn", "ask"))
    discounted = list_price is not None and price < list_price
    if list_price is None:
        found.append(finding("need_list_price", "ask"))
    if below or discounted or list_price is None:
        returns = [item for item in (pilot.get("returns") or []) if str(item).strip()]
        named = bool(returns)
        recorded = bool(list_price is not None and pilot.get("discount_documented") is True)
        if not named and (below or discounted):
            found.append(finding("pilot_return_not_named", "ask"))
        if not recorded and list_price is not None:
            found.append(finding("pilot_not_against_list", "ask"))
        result["conditions"] = {"return_named": named, "recorded_against_list": recorded,
                                "runway_carries_it": runway_ok}
    if below or any(line["left_out"] for line in lines):
        found.append(finding("pilot_cash_scope", "note"))
    transition = pilot.get("transition") or {}
    if transition.get("agreed") is not True:
        found.append(finding("pilot_no_transition", "ask"))
    result["findings"] = found
    result["status"] = status_of(found)
    return result


def discounts_check(data):
    """Gross against net: every discount is time-limited, documented and gets something back."""
    deals = st.get(data, "pricing.discounts", []) or []
    found, rows = [], []
    gross = net = ZERO
    for deal in deals:
        who = str(deal.get("customer", "?"))
        list_price, actual = positive(deal.get("list_price")), None
        try:
            actual = D(deal.get("actual_price"))
        except NotANumber:
            actual = None
        if list_price is None or actual is None or actual < ZERO or actual > list_price:
            found.append(finding("discount_numbers_invalid", "stop", customer=who))
            continue
        gross += list_price
        net += actual
        if actual < list_price:
            if not str(deal.get("reason", "")).strip():
                found.append(finding("discount_no_reason", "ask", customer=who))
            if not [item for item in (deal.get("get") or []) if str(item).strip()]:
                found.append(finding("discount_no_return", "ask", customer=who))
            if not st.is_date(deal.get("until")):
                found.append(finding("discount_no_end_date", "ask", customer=who))
        rows.append({"customer": who, "list_price": list_price, "actual_price": actual,
                     "discount": (list_price - actual) / list_price})
    if not deals:
        found.append(finding("discounts_empty", "note"))
    return {"deals": rows, "gross": gross, "net": net,
            "average_discount": (gross - net) / gross if gross > ZERO else None,
            "findings": found, "status": status_of(found)}
