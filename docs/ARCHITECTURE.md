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

1. Create `bizdev-cbo/skills/<name>/` with `SKILL.md`, `data/`, `references/` and `scripts/<name>_engine/`.
2. Add it to `SKILLS` in `tools/build.py`, and its roles to `ROLES` if it has any.
3. Put its guide under `docs/guides/<name>/` with a `coverage.json`.
4. Write its questions in `data/interview.json`. Every skill interviews first.
5. Read and write the same venture file under its own section.
