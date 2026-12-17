# Architecture

## The idea

A skill has two halves. The model interviews the founder and phrases the answer. Code does everything that can be computed or checked: arithmetic, consistency, what to ask next, what a role may see. Where an answer depends on business judgement, the code shows the picture and asks; the founder decides.

## Layout

```
.claude-plugin/marketplace.json     one marketplace, one plugin
bizdev-cbo/                         the plugin
  .claude-plugin/plugin.json
  agents/                           generated from the pricing role files, never edited
  skills/<name>/                    ten skills, each a folder that works on its own
    SKILL.md                        the flow, short
    references/                     the method in one page, and in pricing one file per role
    data/                           tables.json, interview.json, i18n.json, and a copy of the shared tables
    scripts/<program>.py            the entry point, written by the build
    scripts/<package>/              the engine
      _core/                        the shared core, copied in by the build
core/bizdev_core/                   the shared core, the one place it is edited
core/shared.json                    the shared tables, the one place they are edited
tools/                              build.py, guide.py, mutate.py, make_assets.py
tests/                              the suite and example ventures
docs/                               this file, assumptions, specification, guides
evals/                              scenarios for a run with a model
assets/                             the README pictures and their SVG sources, drawn by tools/make_assets.py
licenses/                           the license text of every source listed in THIRD_PARTY_NOTICES.md
```

A skill folder works on its own. That is why the shared core is copied into each skill by `tools/build.py` and not imported from outside it, and why the agents are generated from files inside the skill.

## The skills

| Skill | Program | Section of the venture file |
| --- | --- | --- |
| bizdev-cbo, the super agent | `cbo.py` | `cbo` |
| icp-friction | `icp.py` | `icp` |
| direct-sales | `direct.py` | `sales` |
| sales-call | `call.py` | `calls` |
| coalition-selling | `coalition.py` | `coalition` |
| proof-of-value | `pov.py` | `pov` |
| pricing-pincer | `pincer.py` | `pricing` |
| funnel-pipeline | `funnel.py` | `funnel` |
| indirect-gtm | `indirect.py` | `indirect` |
| advisory-board | `advisory.py` | `advisory` |

Nine skills do the work and one, the super agent, connects them: it routes between them and reads what one of them found for another. No skill imports another. They meet in the venture file.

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
| `referrals` | What one skill found that another skill handles: recorded in the venture file by the skill that found it |
| `kit` | The command line every later skill shares |

## The shared command line

Every skill built after pricing-pincer runs on `kit`. The skill describes itself: its name, its section in the venture file, the tables it lists and the commands it adds. What the skills have in common is written once.

| Part | What `kit` does |
| --- | --- |
| Frame | `init`, `interview`, `answer`, `set`, `doctor`, exit codes, `--write`, `--out`, `--lang`, `--today` |
| Leads and effort | `lead`, `move`, `next`, `stop`, `log`, `talk`. A skill takes the ones it needs |
| Records | A command for every record spec in the skill's tables: a list, one record per lead, or a mapping |
| Rules | A rule table in JSON names a finding, its severity and the conditions under which it is raised |
| Rows with conditions | A table row can carry its own conditions, checked like a rule. The traffic light of a deal, the readiness gate before a distributor and the routes are written that way |
| Documents | A command returns blocks, and `kit` writes them as Markdown to the screen or to `--out` |
| Referrals | After every command that writes, `kit` records what the skill refers onward, and notes the skill's visit on what the others referred. The super agent is the one skill no referral points to, so its own writes are not noted |
| Self-check | The data files are checked for shape and for both languages, and the source for what it imports and calls |

What counts as a problem is written in the skill's rule tables, where the author can read it and change it. The code only works out the facts the rules ask about, such as how many days a lead has been in its stage.

## The shared tables

`core/shared.json` holds what every skill must name the same way: the stages of a lead, the three phases, customer types, channels, reasons a lead stopped, what a deal rests on, and the four currencies a customer pays in: time, resources, reputation and money. It also holds the record specs of a lead, a conversation and an action. The build copies it into each skill's `data/` folder.

## Routing

`bizdev-cbo` is the super agent: the way into the plugin, and the place the other nine skills send the founder back to. Its routing table is data: every route is a row with the conditions under which it applies, written over two facts of the venture profile, `venture.customer_type` and `venture.stage`. A row lists its steps, and each step names a skill and what that skill is for at that point. The side routes are rows of the same kind over the founder's answers.

The engine picks the one route whose conditions hold, marks every step whose skill already has something in its section of the venture file, and names the first step that has nothing there. It runs no other skill: the model loads the skill the engine names.

The self-check of the super agent fails when a kind of customer at a stage has no route or two, when a route names a skill that is not listed, and when a listed skill is on no route. Routing lives in this skill alone. The other skills name each other in their boundaries, and none of them picks a route. The last section of every one of them sends the founder back to the super agent.

## Referrals

A skill never calls another skill. When one of its findings stands on another skill's ground, the skill names the finding in a `refers` table in its own data, and a `refer` function in its engine says which of those findings hold now. After every command that writes, `kit` records the result in the venture file under `referrals`, by skill:

```
referrals
  <skill>   at (the date), items (code, about, detail), since (the skills that wrote the file afterwards)
```

The skill that finds something does not know who handles it. That is written once, in the `referrals` table of the super agent: a row maps a skill and a finding to the skill that handles it, with a reason in both languages and, when the row is only for one kind of customer or one stage, its conditions. One finding may point to two skills. `route` lists the referrals that apply in the order of that table and raises one finding for each.

| State of a referral | What `route` raises |
| --- | --- |
| The skill it points to has not written the file since | A question for the founder, exit code 1 |
| The skill it points to has written the file since | A note. The founder has been there |
| The skill that raised it wrote again and the finding is gone | Nothing. The referral is removed |
| The skill that raised it wrote again and the finding still holds | A question again |

A referral is a pointer and a question, never a ruling, and it never changes the next step of the route. Only the skill that raised a finding can say it is gone, so a referral is as fresh as the last time that skill wrote the file. The self-check of a skill fails when its `refers` table names a finding no rule raises, and the self-check of the super agent fails for a referral row that names a skill that is not listed, sends a skill to itself, is listed twice, or is for a situation that does not exist. A test holds the two sides together: every row of the super agent's table is a finding the skill it comes from really refers, and every finding a skill refers is in the table.

## The venture file

One JSON document, schema `bizdev-cbo/venture@1`, that every skill reads and writes, so a number is defined once.

```
venture     name, business_model, currency, customer_type, stage
pricing     basis, cost, value, candidates, evidence, pilot (detailed below)
icp         criteria (each with a source and a date), plans (a channel, its people, the next step), reviewed
sales       stage_days, the founder's own limit for a lead in one stage
calls       sheets and setups by lead, debriefs
coalition   maps, deals, plans, objections and lights, each by lead
pov         engagements and clauses, each by lead
funnel      setup (hour_cost, lifetime_value, sides), acquisition (the cost of a deal, by channel)
indirect    readiness, case, kit, partners, and clauses and reports by partner
advisory    need, advisors
cbo         start (has_product, local_buyer, missing_door, missing_trust)
referrals   by skill: what it found that another skill handles (detailed above)
```

Every section also holds `answers`: the founder's answers to that skill's interview, verbatim, by question id.

The pricing section in full:

```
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

In pricing, only `venture.*`, `pricing.basis.*`, `pricing.context.*` and `pricing.pilot.*` can be set directly. Costs, value and evidence enter only through a role's hand-off and the gate. In the other skills, `set` takes `venture.*` and the skill's own section, and every record goes through a command that checks each field against the record's description in the skill's tables.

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

## The three roles of pricing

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
8. List it in the `skills` table of the super agent, with its section, and put it on a route or a side route. The self-check of the super agent fails for a listed skill that no route reaches.
9. End its `SKILL.md` with the section that sends the founder back to the super agent. When one of its findings stands on another skill's ground, name it in a `refers` table, write the `refer` function, and add a row for it to the `referrals` table of the super agent.

## Twins

A twin is a skill that also has a repository of its own. By the author's decision of 17 December 2026 such a skill lives in both places, so that a founder can take that one skill or the whole package, and every change to it is made in both.

- The folder here is the same folder as in the twin's repository, file for file. It is not built on the shared core, the build generates no part of it, and it does not read the venture file.
- It is a guest: it is listed in `TWINS` in `tools/build.py`, not in `SKILLS`, and the super agent does not route to it.
- `tools/twins.json` records the repository of every twin and the fingerprint of its folder. A change that is made here only fails `tests/test_twins.py`, and the message says to make it in both places and then run `python3 tools/twin.py --lock`.
- `python3 tools/twin.py --against <name> <path>` compares the folder with a checkout of the twin's repository, file by file. The twin's repository runs the same comparison in a workflow of its own.
- The twin's tests, its mutation run and its behavior cases live in its own repository. Here it is checked by its self-check, by the house rules, and by the lock.

The first twin is `pilot-agreement-traffic-light`.
