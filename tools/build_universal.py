#!/usr/bin/env python3
"""Build one platform-agnostic download per skill (Claude, ChatGPT, Gemini, other agents).

Each download is <slug>.zip holding:
  START-HERE.md                 how to install on each platform
  claude/<slug>.zip             the untouched Claude skill package (also works in Claude Code and other Agent Skills tools)
  chatgpt/INSTRUCTIONS.md       paste into a Custom GPT
  gemini/INSTRUCTIONS.md        paste into a Gem
  KNOWLEDGE.md                  the full manual for ChatGPT / Gemini (SKILL.md + references + data tables)

Usage: python3 build_universal.py <out_dir>
"""
import io, json, os, subprocess, sys, zipfile

ROOT = "/home/claude"
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/out"
BIZ = f"{ROOT}/bizdev-cbo/bizdev-cbo/skills"

# repo, slug, title, folder, official package (or None), extra skills folded into the knowledge
SKILLS = [
    ("american-business-playbook", "american-business-playbook", "American Business Playbook",
     f"{ROOT}/american-business-playbook/skills/american-business-playbook",
     f"{ROOT}/american-business-playbook/dist/american-business-playbook.zip"),
    ("grants-inkind-support-il", "grants-inkind-support-il", "Grants & In-Kind Support IL",
     f"{ROOT}/grants-inkind-support-il/skills/grants-inkind-support-il",
     f"{ROOT}/grants-inkind-support-il/dist/grants-inkind-support-il.zip"),
    ("bant-qualification-coach", "bant-qualification-coach", "BANT Qualification Coach",
     f"{ROOT}/bant-qualification-coach/bant-qualification-coach/skills/bant-qualification-coach", None),
    ("pilot-agreement-traffic-light", "pilot-agreement-traffic-light", "Traffic-Light Pilot Agreements",
     f"{ROOT}/pilot-agreement-traffic-light/skills/pilot-agreement-traffic-light",
     f"{ROOT}/pilot-agreement-traffic-light/dist/pilot-agreement-traffic-light.zip"),
    ("skill-rentgen", "skill-rentgen", "SkillRentgen",
     f"{ROOT}/skill-rentgen/skill-rentgen/skills/skill-rentgen", None),
] + [
    ("bizdev-cbo", s, t, f"{BIZ}/{s}", None) for s, t in [
        ("icp-friction", "ICP & Market Friction"), ("funnel-pipeline", "Funnel & Pipeline"),
        ("sales-call", "Sales Call"), ("direct-sales", "Direct Sales"),
        ("coalition-selling", "Coalition Selling"), ("proof-of-value", "Proof of Value"),
        ("pricing-pincer", "Pricing Pincer"), ("indirect-gtm", "Indirect Go-to-Market"),
        ("advisory-board", "Advisory Board")]
]
AGENT_SUBS = ["icp-friction", "funnel-pipeline", "sales-call", "direct-sales", "coalition-selling",
              "proof-of-value", "pricing-pincer", "indirect-gtm", "advisory-board"]
SKIP_DIRS = {"__pycache__", ".git", "tests"}
DATA_EXT = {".json", ".csv", ".yaml", ".yml", ".tsv"}
FIXED = (2026, 12, 17, 0, 0, 0)


def frontmatter_desc(skill_md):
    txt = open(skill_md, encoding="utf-8").read()
    if txt.startswith("---"):
        import yaml
        meta = yaml.safe_load(txt.split("---")[1]) or {}
        return " ".join(str(meta.get("description", "")).split())
    return ""


def zip_folder(folder):
    """Zip a skill folder with the folder name at the top, deterministic order."""
    buf = io.BytesIO()
    base = os.path.basename(folder)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, dns, fns in os.walk(folder):
            dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
            for fn in sorted(fns):
                if fn.endswith(".pyc"):
                    continue
                p = os.path.join(dp, fn)
                arc = os.path.join(base, os.path.relpath(p, folder))
                zi = zipfile.ZipInfo(arc, FIXED)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, open(p, "rb").read())
    return buf.getvalue()


def knowledge(folder, title):
    parts = [f"# {title}: the full manual\n",
             "This file holds the skill's instructions (SKILL.md), its reference pages and its data tables. "
             "On a platform without code execution, apply the rules in the tables by hand and say so.\n"]
    parts.append(f"\n\n<!-- FILE: SKILL.md -->\n\n" + open(f"{folder}/SKILL.md", encoding="utf-8").read())
    for sub in ("references", "rules", "data", "i18n"):
        d = os.path.join(folder, sub)
        if not os.path.isdir(d):
            continue
        for dp, dns, fns in os.walk(d):
            dns[:] = sorted(x for x in dns if x not in SKIP_DIRS)
            for fn in sorted(fns):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, folder)
                ext = os.path.splitext(fn)[1].lower()
                try:
                    body = open(p, encoding="utf-8").read()
                except UnicodeDecodeError:
                    continue
                if ext == ".md":
                    parts.append(f"\n\n<!-- FILE: {rel} -->\n\n{body}")
                elif ext in DATA_EXT:
                    lang = "json" if ext == ".json" else ext[1:]
                    parts.append(f"\n\n<!-- FILE: {rel} -->\n\n```{lang}\n{body}\n```")
    return "".join(parts)


def instructions(title, desc, platform):
    files = "KNOWLEDGE.md" if platform == "ChatGPT" else "KNOWLEDGE.md"
    return f"""You are "{title}", a skill built by Nimrod Zemel at Dan Launchpad, Tel Aviv University's venture enhancement program.

What you do: {desc}

Your complete operating manual is the attached file {files}. Read it before your first answer and follow it exactly: its interview, its rules, its outputs and its limits. It wins over your general knowledge.

Rules on {platform}:
1. Ask before you answer, as the manual says: at most three questions a turn, the must-know ones first, each with its reason.
2. This platform does not run the skill's own scripts. Where the manual says to run a script, apply the same rules from the tables in {files} by hand, show the steps, and say that the result was computed by hand.
3. Never invent a source, a number, a quote or a date. Say what you did not check.
4. Answer in the user's language, Hebrew or English. Deliverables meant for others come out in clean English unless the user asks otherwise.
5. Leave every decision to the user. Recommend; do not decide.
"""


START = """# {title}: start here

One download, every platform. Pick yours.

## Claude (claude.ai, desktop, mobile)
1. Open Settings > Capabilities > Skills (on some plans: Customize > Skills).
2. Upload `claude/{slug}.zip` exactly as it is. Do not unzip it.
3. Start a new chat and ask for what you need. The skill turns on by itself.

## Claude Code, Codex, Cursor and other agents that read Agent Skills
Unzip `claude/{slug}.zip` into the agent's skills folder (for Claude Code: `~/.claude/skills/`). The folder holds `SKILL.md`, its references and its scripts.

## ChatGPT (a Custom GPT)
1. Explore GPTs > Create > Configure.
2. Name: {title}. Instructions: paste all of `chatgpt/INSTRUCTIONS.md`.
3. Knowledge: upload `KNOWLEDGE.md`. With Code Interpreter on, upload `claude/{slug}.zip` too, so the GPT can run the skill's scripts.
4. Save, and keep it private or share it inside your team.

## Gemini (a Gem)
1. Gemini > Gems > New Gem.
2. Name: {title}. Instructions: paste all of `gemini/INSTRUCTIONS.md`.
3. Knowledge: add `KNOWLEDGE.md`.
4. Save and start a chat with the Gem.

## Good to know
- Claude runs the skill's code, so its numbers are computed, not estimated. ChatGPT and Gemini follow the same manual by hand and say so.
- Source and updates: {repo_url}
- Built by Nimrod Zemel, Dan Launchpad, Tel Aviv University.
"""


def add(z, name, data):
    zi = zipfile.ZipInfo(name, FIXED)
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = 0o644 << 16
    z.writestr(zi, data if isinstance(data, bytes) else data.encode("utf-8"))


def build(repo, slug, title, folder, official, out_dir):
    desc = frontmatter_desc(f"{folder}/SKILL.md")
    claude_zip = open(official, "rb").read() if official else zip_folder(folder)
    know = knowledge(folder, title)
    repo_url = f"https://github.com/Nimrod-Zemel/{repo}"
    os.makedirs(out_dir, exist_ok=True)
    path = f"{out_dir}/{slug}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        add(z, f"{slug}/START-HERE.md", START.format(title=title, slug=slug, repo_url=repo_url))
        add(z, f"{slug}/claude/{slug}.zip", claude_zip)
        add(z, f"{slug}/chatgpt/INSTRUCTIONS.md", instructions(title, desc, "ChatGPT"))
        add(z, f"{slug}/gemini/INSTRUCTIONS.md", instructions(title, desc, "Gemini"))
        add(z, f"{slug}/KNOWLEDGE.md", know)
    return path, len(know)


def build_agent(out_dir):
    """The super agent: the router plus all nine skills, one Claude package each."""
    slug, title = "bizdev-cbo", "BizDev CBO"
    folder = f"{BIZ}/bizdev-cbo"
    desc = frontmatter_desc(f"{folder}/SKILL.md")
    know = knowledge(folder, title) + "".join(
        "\n\n" + knowledge(f"{BIZ}/{s}", s).replace("# " + s, "# Skill: " + s, 1) for s in AGENT_SUBS)
    repo_url = "https://github.com/Nimrod-Zemel/bizdev-cbo"
    start = START.format(title=title, slug=slug, repo_url=repo_url).replace(
        f"2. Upload `claude/{slug}.zip` exactly as it is. Do not unzip it.",
        "2. Upload every zip in `claude/`, one at a time, exactly as they are: the super agent first, then the nine skills it routes to.")
    path = f"{out_dir}/{slug}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        add(z, f"{slug}/START-HERE.md", start)
        add(z, f"{slug}/claude/bizdev-cbo.zip", zip_folder(folder))
        for s in AGENT_SUBS:
            add(z, f"{slug}/claude/{s}.zip", zip_folder(f"{BIZ}/{s}"))
        add(z, f"{slug}/chatgpt/INSTRUCTIONS.md", instructions(title, desc, "ChatGPT"))
        add(z, f"{slug}/gemini/INSTRUCTIONS.md", instructions(title, desc, "Gemini"))
        add(z, f"{slug}/KNOWLEDGE.md", know)
    return path, len(know)


if __name__ == "__main__":
    res = {}
    for repo, slug, title, folder, official in SKILLS:
        p, k = build(repo, slug, title, folder, official, f"{OUT}/{repo}")
        res[slug] = (p, os.path.getsize(p), k)
    p, k = build_agent(f"{OUT}/bizdev-cbo")
    res["bizdev-cbo"] = (p, os.path.getsize(p), k)
    for s, (p, size, k) in res.items():
        print(f"{s:32s} {size/1024:7.0f} KB  knowledge {k/1024:6.0f} KB  {p}")
