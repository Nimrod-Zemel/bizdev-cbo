# Architecture

## The idea

A skill has two halves. The model interviews the founder and phrases the answer. Code does everything that can be computed or checked: arithmetic, consistency, what to ask next, what a role may see. Where an answer depends on business judgement, the code shows the picture and asks; the founder decides.

## Layout

```
.claude-plugin/marketplace.json     one marketplace, one plugin
bizdev-cbo/                         the plugin
  .claude-plugin/plugin.json
  agents/                           generated from the role files, never edited
  skills/pricing-pincer/
    SKILL.md                        the flow, short
    references/                     the method, and one file per role
    data/                           tables.json, interview.json, i18n.json
    scripts/pincer.py               the entry point
    scripts/pincer_engine/          the engine
      _core/                        the shared core, copied in by the build
core/bizdev_core/                   the shared core, the one place it is edited
core/shared.json                    the shared tables, the one place they are edited
tools/                              build.py, guide.py, mutate.py
tests/                              the suite and example ventures
docs/                               this file, assumptions, specification, guides
evals/                              scenarios for a run with a model
```

A skill folder works on its own. That is why the shared core is copied into each skill by `tools/build.py` and not imported from outside it, and why the agents are generated from files inside the skill.

## The shared core

| Module | What it holds |
| --- | --- |
| `money` | Reading numbers as exact decimals. `1,200.50` is read as written; `1,5` is refused as ambiguous |
| `state` | The venture file: load, save whole through a temporary file, dotted paths |
| `interview` | Which questions to ask next: mandatory first, a few a round, conditions |
| `text` | Findings (note, ask, stop), exit codes and the string table |
| `provenance` | Whether a number was stated by the founder as such |
| `rules` | Rules as data: conditions over a record, and the findings they raise |
| `ledger` | Leads, conversations, the effort log, and records described by a table |
| `kit` | The command line every later skill shares |

## The shared command line

Every skill built after pricing-pincer runs on `kit`. The skill describes itself: its name, its section in the venture file, the tables it lists and the commands it adds. What the skills have in common is written once.

| Part | What `kit` does |
| --- | --- |
| Frame | `init`, `interview`, `answer`, `set`, `doctor`, exit codes, `--write`, `--out`, `--lang`, `--today` |
| Leads and effort | `lead`, `move`, `next`, `stop`, `log`, `talk`. A skill takes the ones it needs |
| Records | A command for every record spec in the skill's tables: a list, one record per lead, or a mapping |
| Rules | A rule table in JSON names a finding, its severity and the conditions under which it is raised |
| Documents | A command returns blocks, and `kit` writes them as Markdown to the screen or to `--out` |
| Self-check | The data files are checked for shape and for both languages, and the source for what it imports and calls |

What counts as a problem is written in the skill's rule tables, where the author can read it and change it. The code only works out the facts the rules ask about, such as how many days a lead has been in its stage.

## The shared tables

`core/shared.json` holds what every skill must name the same way: the stages of a lead, the three phases, customer types, channels, reasons a lead stopped, what a deal rests on, and the four currencies a customer pays in: time, resources, reputation and money. It also holds the record specs of a lead, a conversation and an action. The build copies it into each skill's `data/` folder.

## The venture file

One JSON document, schema `bizdev-cbo/venture@1`, that every skill reads and writes, so a number is defined once.

```
venture    name, business_model, currency, stage
pricing
  basis        unit (customer or unit), period (month or once), units_per_customer,
               lifetime_months, engagement_months, value_horizon_months
  answers      the founder's answers to the interview, verbatim, by question id
  cost         components, not_applicable, target_margin, challenges
  value        alternative, components, challenges
  candidates   the prices the founder is weighing
  evidence     proofs; wtp: price conversations; discounts
  pilot        list_price, pilot_price, months, returns, cash_on_hand, monthly_burn, exclude
```

Only `venture.*`, `pricing.basis.*`, `pricing.context.*` and `pricing.pilot.*` can be set directly. Costs, value and evidence enter only through a role's hand-off and the gate.

Beside the sections, three lists are shared by all skills. A list is created when it is first needed.

```
leads          id, name, customer_type, channel, source, stage, history of stages with dates,
               next_step (text, due), stopped (kind, reason, at_stage, revisit), deal_basis
conversations  id, lead, date, with, channel, source, said, did, signs, supports, minutes
actions        id, date, kind, lead, stage and phase at that moment, who, minutes, cost, note
```

A lead is entered once and every skill sees it. A deal counts only when it rests on a signature or a payment. A letter of intent or a verbal promise is recorded and not counted.

## Findings and exit codes

Every check returns findings. A finding has a code, a severity and parameters; its text comes from `i18n.json` in Hebrew and English.

| Severity | Meaning | Exit code |
| --- | --- | --- |
| note | information | 0 |
| ask | a question for the founder. Never an error | 1 |
| stop | the calculation cannot or must not continue | 2 |
| (error) | bad usage, unreadable file, internal fault | 10 |

An internal fault is always 10, so it can never be read as "ask" or "stop".

## The three roles

```
interview -> answers (verbatim)
packet cost   -> cost role   -> hand-off -> gate -> cost picture  -> floor
packet value  -> value role  -> hand-off -> gate -> value picture -> ceiling
corridor (code)
packet evidence -> evidence role -> hand-off -> gate -> review of each price
roi, pilot, report, equation (code)
```

A packet holds what one role may see. The cost packet holds no value number, the value packet no cost number. The gate (`handoff.intake`) refuses a hand-off with the wrong shape or the other side's fields, merges nothing on a stop, flags ids that disappeared, and asks about every number the founder did not state as such.

## Arithmetic

Decimal throughout. Every conversion multiplies first and divides once, so whole numbers stay whole. Numbers leave the engine rounded to four places in JSON and two in the report.

`floor = full cost / (1 - target margin)`. The ceiling is the customer's annual value converted to the pricing basis. A ceiling below the floor is a negative corridor and a stop.

## Adding a skill

1. Create `bizdev-cbo/skills/<name>/` with `SKILL.md`, `data/`, `references/` and `scripts/<package>/engine.py`. The engine builds a `kit.Skill` and its `main` hands the arguments to `kit.main`.
2. Add it to `SKILLS` and `PROGRAMS` in `tools/build.py`, and its roles to `ROLES` if it has any. The build writes the entry script, the core and the shared tables into the skill.
3. Put its guide under `docs/guides/` with a `coverage.json`. One guide may feed several skills.
4. Write its questions in `data/interview.json`. Every skill interviews first.
5. Write its checks as rule tables and its records as record specs in `data/tables.json`, and every text a person reads in `data/i18n.json`, in Hebrew and in English.
6. Read and write the same venture file under its own section.
7. Add the engine to `TESTS` in `tools/mutate.py`, with the tests that are about it.
