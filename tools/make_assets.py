#!/usr/bin/env python3
"""Draw the README pictures: the header, the social preview and one strip for each part of the road.

    python3 tools/make_assets.py

Writes the SVG sources to assets/src/ and, when `rsvg-convert` is installed,
renders them to PNG in assets/. The READMEs show the PNG files, so they look
the same on every machine. The drawings are original to this repository and
are made of plain shapes and text, nothing traced or imported.

The pictures show the method. Every name and number in them belongs to an
invented venture, the same one the tests use.

Needs, for the PNG step only: `rsvg-convert` (librsvg) and the Inter typeface
(SIL Open Font License 1.1) installed on the machine. Neither is shipped here.
Nothing in a skill or in the tests depends on this script.

The drawing helpers and the two palettes are carried over from
american-business-playbook and grants-inkind-support-IL, by the same author.
"""

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")
SRC = os.path.join(OUT, "src")
LQ, RQ = chr(0x201C), chr(0x201D)

RED, AMBER, GREEN = "#E5534B", "#F2B134", "#3FB27F"

DARK = {
    "name": "dark",
    "bg1": "#0E1830", "bg2": "#18284D",
    "ink": "#F7F4EC", "muted": "#93A3C4",
    "card": "#F7F4EC", "card_opacity": "0.06", "stroke_opacity": "0.55",
}
LIGHT = {
    "name": "light",
    "bg1": "#F7F4EC", "bg2": "#EFEADD",
    "ink": "#14213D", "muted": "#5C6B8A",
    "card": "#FFFFFF", "card_opacity": "0.9", "stroke_opacity": "0.55",
}

FONT = "Inter, 'Inter Display', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
DISPLAY = "'Inter Display', Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO = "'DejaVu Sans Mono', Menlo, Consolas, monospace"


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_open(width, height, p):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">\n'
        "<defs>\n"
        '  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">\n'
        '    <stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/>\n'
        "  </linearGradient>\n"
        '  <marker id="arrow" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">\n'
        '    <path d="M1 1 L11 6 L1 11" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>\n'
        "  </marker>\n"
        "</defs>\n"
        '<rect width="{w}" height="{h}" fill="url(#bg)"/>\n'
    ).format(w=width, h=height, bg1=p["bg1"], bg2=p["bg2"], ink=p["ink"])


def text(x, y, content, p, size=24, weight=400, fill=None, opacity=1.0, anchor="start", family=FONT, spacing=0):
    return (
        '<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        'fill-opacity="{opacity}" text-anchor="{anchor}" letter-spacing="{spacing}">{content}</text>\n'
    ).format(x=x, y=y, family=family, size=size, weight=weight, fill=fill or p["ink"], opacity=opacity,
             anchor=anchor, spacing=spacing, content=esc(content))


def card(x, y, w, h, p, radius=18):
    return (
        '<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{card}" fill-opacity="{co}" '
        'stroke="{ink}" stroke-opacity="{so}" stroke-width="2"/>\n'
    ).format(x=x, y=y, w=w, h=h, r=radius, card=p["card"], co=p["card_opacity"], ink=p["ink"], so=p["stroke_opacity"])


def bubble(x, y, w, h, p, radius=22):
    """A speech bubble drawn as one outline: a rounded card with a tail under its left corner."""
    r = radius
    d = (
        "M{x1} {y} H{x2} A{r} {r} 0 0 1 {xr} {y1} V{y2} A{r} {r} 0 0 1 {x2} {yb} "
        "H{near} L{tip} {yt} L{far} {yb} H{x1} A{r} {r} 0 0 1 {x} {y2} V{y1} A{r} {r} 0 0 1 {x1} {y} Z"
    ).format(x=x, y=y, r=r, x1=x + r, x2=x + w - r, xr=x + w, y1=y + r, y2=y + h - r, yb=y + h, yt=y + h + 26,
             near=x + 66, tip=x + 30, far=x + 38)
    return (
        '<path d="{d}" fill="{card}" fill-opacity="{co}" stroke="{ink}" stroke-opacity="{so}" stroke-width="2" '
        'stroke-linejoin="round"/>\n'
    ).format(d=d, card=p["card"], co=p["card_opacity"], ink=p["ink"], so=p["stroke_opacity"])


def bar(x, y, w, p, opacity=0.38, height=10, color=None):
    return '<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="{c}" fill-opacity="{o}"/>\n'.format(
        x=x, y=y, w=w, h=height, c=color or p["ink"], o=opacity)


def dot(cx, cy, r, color, opacity=1.0):
    return '<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" fill-opacity="{o}"/>\n'.format(cx=cx, cy=cy, r=r, c=color, o=opacity)


def ring(cx, cy, r, p):
    """An empty place: something nobody has filled in yet."""
    return '<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ink}" stroke-opacity="0.5" stroke-width="2" stroke-dasharray="4 5"/>\n'.format(
        cx=cx, cy=cy, r=r, ink=p["ink"])


def ask(cx, cy, color, p):
    """A small round question mark: one thing still to ask."""
    return dot(cx, cy, 15, color) + text(cx, cy + 7, "?", p, size=20, weight=800, fill="#FFFFFF", anchor="middle")


def number(cx, cy, value, p, color=GREEN, opacity=1.0):
    """A step in an order."""
    return dot(cx, cy, 15, color, opacity) + text(cx, cy + 7, str(value), p, size=19, weight=800, fill="#FFFFFF", anchor="middle")


def arrow(x1, y1, x2, y2, p):
    return (
        '<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{ink}" stroke-opacity="0.8" stroke-width="2.5" '
        'stroke-linecap="round" marker-end="url(#arrow)"/>\n'
    ).format(x1=x1, y1=y1, x2=x2, y2=y2, ink=p["ink"])


def tick(cx, cy, p):
    return dot(cx, cy, 15, GREEN) + (
        '<path d="M{a} {b} l5 6 l10 -12" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" '
        'stroke-linejoin="round"/>\n'
    ).format(a=cx - 7, b=cy + 1)


def cross(cx, cy, p):
    return dot(cx, cy, 15, RED) + (
        '<path d="M{a} {b} l10 10 M{c} {b} l-10 10" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round"/>\n'
    ).format(a=cx - 5, b=cy - 5, c=cx + 5)


def pill(x, y, w, label, color, p, size=18):
    """A small rounded label in one colour."""
    return (
        '<rect x="{x}" y="{y}" width="{w}" height="36" rx="18" fill="{c}" fill-opacity="0.16" stroke="{c}" stroke-width="2"/>\n'.format(x=x, y=y, w=w, c=color)
        + text(x + w / 2.0, y + 24, label, p, size=size, weight=700, anchor="middle")
    )


def said(words):
    """A line somebody said, in curly quotes."""
    return LQ + words + RQ


def caption(cx, words, p):
    return text(cx, 362, words, p, size=20, fill=p["muted"], anchor="middle")


# --------------------------------------------------------------------- header

def cover(w, h, left, right, big, scale):
    """The name, the promise, and three things a founder says with what each one gets."""
    p = DARK
    out = [svg_open(w, h, p)]
    size = lambda value: int(round(value * scale))
    for index, color in enumerate((GREEN, AMBER, RED)):
        out.append(dot(left + size(12) + index * size(34), 150, size(11), color))
    out.append(text(left, 210, "SKILLS FOR EARLY-STAGE FOUNDERS", p, size=size(21), weight=600, fill=p["muted"], spacing=3))
    out.append(text(left - 4, 210 + size(108), "BizDev", p, size=big, weight=800, family=DISPLAY, spacing=-3))
    out.append(text(left - 4, 210 + size(108) + big + 2, "CBO", p, size=big, weight=800, family=DISPLAY, spacing=-3))
    base = 210 + size(108) + big + 2
    out.append(text(left, base + size(68), "From the first conversation to a signed deal.", p, size=size(34), weight=500, opacity=0.92))
    out.append(text(left, base + size(116), "Interviews first. Computes in code. The founder decides.", p, size=size(22), fill=p["muted"]))
    rows = [
        (said("Where do we start selling?"), GREEN, "a route, read from a table", 444),
        (said("Is 1,500 a month too low?"), AMBER, "a floor, a ceiling, a corridor", 428),
        (said("Great meeting. Is the deal closed?"), RED, "judged by the map, not the mood", 540),
    ]
    y = 96
    for quote, color, meaning, width in rows:
        x = right
        out.append(bubble(x, y, size(width), 70, p))
        out.append(text(x + 30, y + 45, quote, p, size=size(27), weight=500))
        out.append(
            '<path d="M{a} {b} v26 h30" fill="none" stroke="{ink}" stroke-opacity="0.55" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" marker-end="url(#arrow)"/>\n'.format(a=x + 96, b=y + 82, ink=p["ink"])
        )
        out.append(dot(x + 152, y + 108, 10, color))
        out.append(text(x + 174, y + 116, meaning, p, size=size(23), weight=600, opacity=0.95))
        y += 164
    out.append("</svg>\n")
    return "".join(out)


def header():
    """The banner at the top of the README, 1600 by 640."""
    return cover(1600, 640, left=96, right=980, big=104, scale=1.0)


def social_preview():
    """The same cover at 1280 by 640, the size GitHub asks for a social preview."""
    return cover(1280, 640, left=72, right=744, big=88, scale=0.86)


# ---------------------------------------------------------------------- strips

def rows(x, y, lines, p, step=84):
    """Lines in a card: a mark, what it is, and under it where it came from."""
    out = []
    for index, (mark, label, note) in enumerate(lines):
        cy = y + index * step
        out.append({"tick": tick, "cross": cross}[mark](x, cy, p) if mark in ("tick", "cross") else ask(x, cy, AMBER, p))
        out.append(text(x + 36, cy + 4, label, p, size=23, weight=600))
        out.append(text(x + 36, cy + 32, note, p, size=18, fill=p["muted"]))
    return "".join(out)


def route_strip(p):
    """The route: what was asked, the two questions with the condition, and the skills in order."""
    out = [svg_open(1600, 400, p)]
    out.append(bubble(96, 96, 440, 150, p))
    out.append(text(130, 156, LQ + "We have a first product.", p, size=30, weight=600))
    out.append(text(130, 204, "Where do we start?" + RQ, p, size=30, weight=600))
    out.append(caption(316, "what you asked", p))
    out.append(arrow(576, 190, 646, 190, p))
    out.append(card(682, 44, 470, 280, p))
    out.append(rows(728, 96, [("tick", "the main customer", "you said: a large organization"),
                              ("tick", "the stage of the venture", "you said: first customers"),
                              ("tick", "a product a customer can try", "you said: yes")], p))
    out.append(caption(917, "two questions, and one condition", p))
    out.append(arrow(1186, 190, 1242, 190, p))
    steps = [("research on the lead", 1.0), ("the sales call", 0.6), ("the coalition map", 0.45), ("a Proof of Value", 0.3)]
    for index, (label, strength) in enumerate(steps):
        y = 36 + index * 74
        out.append(card(1276, y, 256, 58, p, radius=14))
        out.append(number(1310, y + 29, index + 1, p, opacity=strength))
        out.append(text(1338, y + 36, label, p, size=19, weight=600))
    out.append(caption(1404, "the route, read from a table", p))
    out.append("</svg>\n")
    return "".join(out)


def reach_strip(p):
    """Whom to reach: the profile with its sources, what the customer did, and the funnel in counts."""
    out = [svg_open(1600, 400, p)]
    out.append(card(96, 44, 470, 280, p))
    out.append(rows(142, 96, [("tick", "clinics with 20 to 80 staff", "from 4 conversations"),
                              ("tick", "the owner signs alone", "from 2 conversations"),
                              ("ask", "pays for every seat", "an assumption, no conversation yet")], p))
    out.append(caption(331, "every criterion, with its source", p))
    out.append(card(626, 44, 380, 280, p))
    out.append(text(656, 88, "what the customer did", p, size=22, weight=700))
    for index, (label, paid) in enumerate((("time", True), ("resources", True), ("reputation", False), ("money", False))):
        y = 130 + index * 48
        out.append(tick(672, y, p) if paid else ring(672, y, 14, p))
        out.append(text(704, y + 8, label, p, size=22, weight=500, opacity=1.0 if paid else 0.6))
    out.append(caption(816, "signs are deeds, in four currencies", p))
    out.append(text(1066, 88, "leads, by how far they got", p, size=22, weight=700))
    for index, (count, label, width) in enumerate(((24, "approached", 300), (9, "talked", 170), (3, "trying", 92), (1, "paying", 46))):
        y = 124 + index * 52
        out.append(text(1104, y + 14, str(count), p, size=26, weight=800, anchor="end", family=DISPLAY))
        out.append(bar(1122, y - 6, width, p, opacity=0.9 - index * 0.17, height=26, color=GREEN))
        out.append(text(1122 + width + 14, y + 13, label, p, size=18, fill=p["muted"]))
    out.append(caption(1296, "the funnel, in counts", p))
    out.append("</svg>\n")
    return "".join(out)


def talk_strip(p):
    """The conversation: research before the call, four letters after it, and the map behind the deal."""
    out = [svg_open(1600, 400, p)]
    out.append(card(96, 44, 470, 280, p))
    out.append(text(126, 88, "the lead sheet", p, size=22, weight=700))
    out.append(rows(142, 140, [("tick", "opened three branches this year", "a fact: their own announcement"),
                               ("ask", "claims are still keyed by hand", "a hypothesis: to check in the call")], p))
    out.append(caption(331, "research before the call", p))
    out.append(card(626, 44, 380, 280, p))
    out.append(text(656, 88, "after the call", p, size=22, weight=700))
    for index, (letter, mark) in enumerate((("B", "tick"), ("A", "ask"), ("N", "tick"), ("T", "ring"))):
        x = 656 + index * 84
        out.append(card(x, 116, 68, 96, p, radius=12))
        out.append(text(x + 34, 178, letter, p, size=46, weight=800, anchor="middle", family=DISPLAY))
        cy = 252
        out.append(tick(x + 34, cy, p) if mark == "tick" else ask(x + 34, cy, AMBER, p) if mark == "ask" else ring(x + 34, cy, 14, p))
    out.append(caption(816, "four letters, from what was said", p))
    out.append(card(1066, 44, 466, 280, p))
    out.append(text(1096, 88, "who has to say yes", p, size=22, weight=700))
    out.append(pill(1410, 62, 96, "yellow", AMBER, p, size=17))
    seats = (("the champion", GREEN), ("the economic buyer", None), ("the end user", GREEN), ("IT and security", AMBER),
             ("procurement & legal", None), ("finance", AMBER), ("the blocker", RED))
    for index, (name, color) in enumerate(seats):
        x, y = (1108, 126 + index * 46) if index < 4 else (1322, 126 + (index - 4) * 46)
        out.append(dot(x, y, 10, color) if color else ring(x, y, 10, p))
        out.append(text(x + 22, y + 7, name, p, size=18, weight=500, opacity=1.0 if color else 0.6))
    out.append(caption(1299, "the colour of the deal, by the map", p))
    out.append("</svg>\n")
    return "".join(out)


def proof_strip(p):
    """Proof and price: the clauses of the agreement by tier, and the corridor between the floor and the ceiling."""
    out = [svg_open(1600, 400, p)]
    out.append(card(96, 44, 470, 280, p))
    out.append(text(126, 88, "the agreement, clause by clause", p, size=22, weight=700))
    for index, (name, color, agreed, of) in enumerate((("must", RED, 5, 5), ("wanted", AMBER, 3, 5), ("jackpot", GREEN, 1, 4))):
        y = 116 + index * 64
        out.append(pill(126, y, 124, name, color, p))
        for place in range(of):
            cx = 286 + place * 34
            out.append(dot(cx, y + 18, 11, color) if place < agreed else ring(cx, y + 18, 11, p))
        out.append(text(476, y + 25, "%d of %d" % (agreed, of), p, size=19, family=MONO, opacity=0.9))
    out.append(caption(331, "fourteen clauses, in three tiers", p))
    scale = lambda value: 660 + value * 0.064
    floor, proven, ceiling = scale(2000), scale(7500), scale(12000)
    out.append(bar(floor, 150, proven - floor, p, opacity=0.34, height=64, color=GREEN))
    out.append(bar(proven, 150, ceiling - proven, p, opacity=0.14, height=64, color=GREEN))
    for x in (floor, ceiling):
        out.append('<line x1="{x}" y1="112" x2="{x}" y2="252" stroke="{ink}" stroke-width="3" stroke-linecap="round"/>\n'.format(x=x, ink=p["ink"]))
    out.append('<line x1="{x}" y1="150" x2="{x}" y2="214" stroke="{ink}" stroke-opacity="0.6" stroke-width="2" stroke-dasharray="4 6"/>\n'.format(x=proven, ink=p["ink"]))
    out.append(text(floor, 92, "floor 2,000", p, size=22, weight=700, anchor="middle"))
    out.append(text(floor, 282, "from the full cost", p, size=18, fill=p["muted"], anchor="middle"))
    out.append(text(ceiling, 92, "ceiling 12,000", p, size=22, weight=700, anchor="middle"))
    out.append(text(ceiling, 282, "from the customer's value", p, size=18, fill=p["muted"], anchor="middle"))
    out.append(text(proven, 138, "proven 7,500", p, size=18, fill=p["muted"], anchor="middle"))
    out.append(dot(scale(1500), 182, 11, RED))
    out.append(text(scale(1500) - 18, 189, "1,500", p, size=19, weight=700, anchor="end"))
    out.append(dot(scale(3000), 182, 11, GREEN))
    out.append(text(scale(3000) + 20, 189, "3,000", p, size=19, weight=700))
    out.append(text(1034, 189, "the corridor", p, size=20, weight=600, anchor="middle", opacity=0.9))
    out.append(caption((floor + ceiling) / 2.0, "a floor, a ceiling, and what each price leaves", p))
    out.append("</svg>\n")
    return "".join(out)


def side_strip(p):
    """The side routes: the gate before a distributor, and the need that picks the kind of advisor."""
    out = [svg_open(1600, 400, p)]
    out.append(card(96, 44, 690, 280, p))
    out.append(text(126, 88, "before a distributor", p, size=22, weight=700))
    out.append(pill(576, 62, 184, "the gate is closed", RED, p, size=17))
    gate = (("sold it yourself, twice or more", True), ("a written case study", True), ("the sales cycle, described", True),
            ("a price list and the margin", False), ("installs without a founder", True), ("the kit for the partner", False))
    for index, (label, holds) in enumerate(gate):
        x, y = (142, 132 + index * 60) if index < 3 else (480, 132 + (index - 3) * 60)
        out.append(tick(x, y, p) if holds else cross(x, y, p))
        out.append(text(x + 30, y + 7, label, p, size=18, weight=500))
    out.append(caption(441, "a gate of six, before you approach one", p))
    out.append(card(846, 44, 686, 280, p))
    out.append(text(876, 88, "what the venture needs most", p, size=22, weight=700))
    needs = (("the management challenge", "a CEO Mentor", False), ("the business breakthrough", "a Rainmaker", True), ("building trust", "a Domain Expert", False))
    for index, (need, kind, chosen) in enumerate(needs):
        y = 132 + index * 62
        out.append(dot(892, y, 10, GREEN) if chosen else ring(892, y, 10, p))
        out.append(text(916, y + 7, need, p, size=20, weight=600 if chosen else 500, opacity=1.0 if chosen else 0.6))
        out.append(arrow(1206, y, 1266, y, p))
        out.append(text(1292, y + 7, kind, p, size=20, weight=700 if chosen else 500, opacity=1.0 if chosen else 0.6))
    out.append(caption(1189, "the need picks the kind of advisor", p))
    out.append("</svg>\n")
    return "".join(out)


STRIPS = (("the-route", route_strip), ("whom-to-reach", reach_strip), ("the-conversation", talk_strip),
          ("proof-and-price", proof_strip), ("side-routes", side_strip))


def drawings():
    files = [("header", header()), ("social-preview", social_preview())]
    for name, maker in STRIPS:
        files.append((name, maker(DARK)))
        files.append((name + "-light", maker(LIGHT)))
    return files


def main():
    os.makedirs(SRC, exist_ok=True)
    renderer = shutil.which("rsvg-convert")
    made = drawings()
    for name, svg in made:
        source = os.path.join(SRC, name + ".svg")
        with open(source, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(svg)
        if renderer:
            subprocess.run([renderer, "--format", "png", "--output", os.path.join(OUT, name + ".png"), source], check=True)
    print("%d drawings written to assets/src/%s" % (len(made), "" if renderer else " (rsvg-convert not found: no PNG files rendered)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
