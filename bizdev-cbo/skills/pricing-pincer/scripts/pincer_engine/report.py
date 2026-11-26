"""Render the state of a pricing run as Markdown. Deterministic: same file, same report."""

from . import calc
from ._core import state as st
from ._core.money import out, positive
from ._core.text import finding


def money(value):
    if value is None:
        return "?"
    return "{:,}".format(out(value, 2))


def percent(value):
    if value is None:
        return "?"
    return "{}%".format(out(value * 100, 1))


def multiple(value):
    return "x{}".format(out(value, 1))


def _cell(value):
    return " ".join(str(value).replace("|", "/").split())


def _table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(_cell(cell) for cell in row) + " |")
    return lines


def render(data, tables, strings, lang="he"):
    def t(key, **params):
        return strings.t(key, lang, **params)

    cost = calc.cost_picture(data, tables)
    value = calc.value_picture(data, tables)
    span = calc.corridor(data, tables)
    basis = cost["basis"]
    computed = []
    lines = ["# " + t("report.title"), ""]
    venture = st.get(data, "venture", {}) or {}
    if venture.get("name"):
        lines.append("- " + t("line.venture", name=_cell(venture["name"])))
    if venture.get("currency"):
        lines.append("- " + t("line.currency", currency=_cell(venture["currency"])))
    lines += ["- " + t("report.basis", unit=t("unit." + basis["unit"]) if basis["unit"] in calc.UNITS else "?",
                       period=t("period." + basis["period"]) if basis["period"] in calc.PERIODS else "?"), ""]

    lines += ["## " + t("report.cost"), ""]
    if cost["components"]:
        groups = tables["cost_groups"]
        lines += _table([t("col.group"), t("col.component"), t("col.formula"), t("col.amount")],
                        [[groups[row["group"]][lang], row["label"], row["formula"] or "?", money(row["amount"])]
                         for row in cost["components"]])
        lines.append("")
    if cost["full_cost"] is not None:
        lines.append("- " + t("line.full_cost", amount=money(cost["full_cost"])))
        computed.append(t("word.cost"))
    if cost["target_margin"] is not None:
        lines.append("- " + t("line.target_margin", percent=percent(cost["target_margin"])))
    if cost["floor"] is not None:
        lines.append("- " + t("line.floor", amount=money(cost["floor"])))
        computed.append(t("word.floor"))
    else:
        lines.append("- " + t("line.floor_missing"))
    lines.append("")

    lines += ["## " + t("report.value"), ""]
    if value["alternative"]:
        lines += [t("line.alternative", text=_cell(value["alternative"])), ""]
    if value["components"]:
        kinds, sources = tables["value_kinds"], tables["source_types"]
        lines += _table([t("col.kind"), t("col.component"), t("col.source"), t("col.annual")],
                        [[kinds[row["kind"]][lang], row["label"],
                          sources[row["source_type"]][lang] if row["source_type"] in sources else "?",
                          money(row["annual"]) if row["counted"] else "-"]
                         for row in value["components"]])
        lines.append("")
    if value["ceiling_claimed"] is not None:
        lines.append("- " + t("line.ceiling_claimed", amount=money(value["ceiling_claimed"])))
        lines.append("- " + t("line.ceiling_proven", amount=money(value["ceiling_proven"])))
        computed.append(t("word.ceiling"))
    else:
        lines.append("- " + t("line.ceiling_missing"))
    lines.append("")

    lines += ["## " + t("report.corridor"), ""]
    if span["sign"] == "positive":
        factors = tables["position_factors"]
        lines += [t("line.corridor_positive", floor=money(span["floor"]),
                    ceiling=money(span["ceiling_claimed"]), gap=money(span["gap"])), "",
                  t("line.corridor_principle"), "",
                  "- " + t("line.pull_up", items=", ".join(item[lang] for item in factors["higher"])),
                  "- " + t("line.pull_down", items=", ".join(item[lang] for item in factors["lower"])), ""]
        computed.append(t("word.corridor"))
    elif span["sign"] == "negative":
        lines += [t("finding.negative_corridor_below_cost" if span["below_cost"] else "finding.negative_corridor"),
                  "", t("line.diagnosis"), ""]
        lines += ["{}. {}".format(index + 1, item[lang]) for index, item in enumerate(span["diagnosis"])]
        lines.append("")
        computed.append(t("word.corridor"))
    else:
        lines += [t("finding.corridor_incomplete"), ""]

    table = calc.roi_table(data, tables)
    proofs = calc.evidence_view(data, tables)
    if table["rows"]:
        lines += ["## " + t("report.candidates"), ""]
        lines += _table([t("col.price"), t("col.position"), t("col.keeps"), t("col.multiple"),
                         t("col.share"), t("col.margin"), t("col.agreed")],
                        [[money(row["price"]), t("position." + row["position"]), money(row["customer_keeps"]),
                          multiple(row["customer_multiple"]), percent(row["share_captured"]),
                          percent(row["margin_on_full_cost"]),
                          t("word.yes") if row["agreed_in_writing"] else t("word.no")]
                         for row in table["rows"]])
        lines.append("")
        top = max(table["rows"], key=lambda row: row["price"])
        lines += [t("line.investor", price=money(top["price"]), percent=percent(top["gross_margin_delivery"])), ""]
        computed.append(t("word.roi"))
        prices = {row["id"]: row["price"] for row in table["rows"]}
        review = [item for item in proofs["review"] if item.get("id") in prices]
        if review:
            lines += ["### " + t("report.review"), "", t("line.review_note"), ""]
            lines += _table([t("col.price"), t("col.holds"), t("col.because"), t("col.missing")],
                            [[money(prices[item["id"]]), t("holds." + item["holds"]),
                              item.get("because") or "-", item.get("missing") or "-"] for item in review])
            lines.append("")

    band = calc.wtp_band(data)
    lines += ["## " + t("report.wtp"), ""]
    if band["conversations"]:
        lines.append("- " + t("line.wtp_count", count=band["conversations"]))
        if band["expected_low"] is not None and band["expected_low"] == band["expected_high"]:
            lines.append("- " + t("line.wtp_expected_one", amount=money(band["expected_low"])))
        elif band["expected_low"] is not None:
            lines.append("- " + t("line.wtp_expected", low=money(band["expected_low"]), high=money(band["expected_high"])))
        if band["too_cheap_max"] is not None:
            lines.append("- " + t("line.wtp_too_cheap", amount=money(band["too_cheap_max"])))
        if band["too_expensive_min"] is not None:
            lines.append("- " + t("line.wtp_too_expensive", amount=money(band["too_expensive_min"])))
    else:
        lines.append(t("line.wtp_none"))
    lines.append("")

    lines += ["## " + t("report.evidence"), ""]
    if proofs["highest_agreed_price"] is not None:
        lines.append("- " + t("line.highest_agreed", amount=money(proofs["highest_agreed_price"])))
    else:
        lines.append("- " + t("line.no_agreed"))
    labels = {row["id"]: row["label"] or row["id"] for row in value["components"]}
    missing = [_cell(labels.get(item, item)) for item in proofs["components_without_evidence"]]
    lines.append("- " + t("line.without_evidence", items=", ".join(missing) if missing else t("word.none")))
    lines.append("")

    findings = cost["findings"] + value["findings"] + span["findings"] + band["findings"] + proofs["findings"]
    pricing = data.get("pricing", {})
    if pricing.get("pilot"):
        pilot = calc.pilot_check(data, tables)
        findings += pilot["findings"]
        lines += ["## " + t("report.pilot"), ""]
        if pilot.get("kind"):
            lines.append("- " + t("finding.pilot_" + pilot["kind"]))
        if pilot.get("discount") is not None:
            lines.append("- " + t("line.pilot_discount", list=money(pilot["list_price"]),
                                  price=money(pilot["pilot_price"]), percent=percent(pilot["discount"])))
        if pilot.get("cash_cost") is not None:
            lines.append("- " + t("line.pilot_cash", cost=money(pilot["cash_cost"]), revenue=money(pilot["revenue"])))
            lines.append("- " + t("line.pilot_net_cost", amount=money(pilot["net_cost"])))
            left_out = [_cell(line["label"]) for line in pilot["cash_lines"] if line["left_out"]]
            if left_out:
                lines.append("- " + t("line.pilot_left_out", items=", ".join(left_out)))
            computed.append(t("word.pilot"))
        if pilot.get("runway_before") is not None:
            lines.append("- " + t("line.pilot_runway", before=out(pilot["runway_before"], 1),
                                  after=out(pilot["runway_after"], 1)))
        conditions = pilot.get("conditions") or {}
        if conditions:
            def answer(flag):
                return t("word.unknown") if flag is None else t("word.yes" if flag else "word.no")

            lines.append("- " + t("line.condition_return", answer=answer(conditions["return_named"])))
            lines.append("- " + t("line.condition_list", answer=answer(conditions["recorded_against_list"])))
            lines.append("- " + t("line.condition_runway", answer=answer(conditions["runway_carries_it"])))
        lines.append("")
    if pricing.get("discounts"):
        deals = calc.discounts_check(data)
        findings += deals["findings"]
        if deals["average_discount"] is not None:
            lines += ["## " + t("report.discounts"), "",
                      "- " + t("line.discounts", gross=money(deals["gross"]), net=money(deals["net"]),
                               percent=percent(deals["average_discount"])), ""]

    seen, questions = set(), []
    for item in localize(findings, tables, lang):
        text = strings.t("finding." + item["code"], lang, **item["params"])
        if item["severity"] != "note" and text not in seen:
            seen.add(text)
            questions.append(text)
    challenges = cost["challenges"] + value["challenges"] + (pricing.get("evidence_challenges") or [])
    for challenge in challenges:
        text = _cell(challenge)
        if text and text not in seen:
            seen.add(text)
            questions.append(text)
    if questions:
        lines += ["## " + t("report.questions"), ""]
        lines += ["{}. {}".format(index + 1, text) for index, text in enumerate(questions)]
        lines.append("")

    lines += ["## " + t("report.footer"), "",
              "- " + t("line.computed", items=", ".join(computed) if computed else t("word.none")),
              "- " + t("line.not_checked"), ""]
    return "\n".join(lines)


def equation(data, tables, strings, lang="he", price=None):
    """The one-page value equation to show the customer, built from their own numbers.

    Returns (text, findings). The page never holds the venture's costs, the
    floor or a margin: those are internal. It is refused while a number has no
    source, in a negative corridor, and for a price above the customer's value.
    """
    def t(key, **params):
        return strings.t(key, lang, **params)

    value = calc.value_picture(data, tables)
    found = [item for item in value["findings"]
             if item["severity"] == "stop" or item["code"] in ("value_no_source", "value_empty")
             or item["code"].startswith("need_")]
    if value["ceiling_claimed"] is None or found:
        return None, found or [finding("corridor_incomplete", "ask")]
    offered = None
    if price is not None:
        span = calc.corridor(data, tables)
        if span["sign"] == "negative":
            return None, span["findings"]
        offered = positive(price)
        if offered is None:
            return None, [finding("candidate_price_invalid", "stop", id="price", name=str(price))]
        if offered > value["ceiling_claimed"]:
            return None, [finding("equation_price_above_value", "stop")]
    basis = value["basis"]
    lines = ["# " + t("page.title"), ""]
    name = (st.get(data, "venture", {}) or {}).get("name")
    if name:
        lines.append("- " + t("line.venture", name=_cell(name)))
    if value["alternative"]:
        lines.append("- " + t("page.alternative", text=_cell(value["alternative"])))
    kinds = tables["value_kinds"]
    counted = [row for row in value["components"] if row["counted"]]
    rows = []
    for row in counted:
        label = row["label"]
        if row.get("probability") is not None:
            label += " (%s)" % t("page.risk", probability=percent(row["probability"]), damage=money(row["damage"]))
        rows.append([kinds[row["kind"]][lang], label, row["source"], money(row["annual"])])
    lines += [""] + _table([t("col.kind"), t("col.component"), t("col.source_text"), t("col.annual")], rows) + [""]
    lines.append("- " + t("page.total", amount=money(value["annual_claimed"])))
    if value["annual_proven"] > 0:
        lines.append("- " + t("page.own", amount=money(value["annual_proven"])))
    supporting = [_cell(row["label"]) for row in value["components"] if not row["counted"] and row["label"]]
    if supporting:
        lines.append("- " + t("page.supporting", items=", ".join(supporting)))
    if offered is not None:
        worth = value["ceiling_claimed"]
        lines.append("- " + t("page.price", price=money(offered),
                              basis=t("unit." + basis["unit"]) + ", " + t("period." + basis["period"]),
                              value=money(worth), keeps=money(worth - offered), multiple=out(worth / offered, 1)))
    lines += ["", t("page.sources"), ""]
    return "\n".join(lines), []


def localize(findings, tables, lang):
    """Fill in the names a finding's text needs, in the reader's language."""
    result = []
    for item in findings:
        params = dict(item["params"])
        if "group" in params and "name" not in params:
            group = tables["cost_groups"].get(params["group"])
            params["name"] = group[lang] if group else str(params["group"])
        result.append({"code": item["code"], "severity": item["severity"], "params": params})
    return result
