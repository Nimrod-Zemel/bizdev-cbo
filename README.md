# bizdev-cbo

Business development skills for early-stage founders, built from Dan Launchpad's guides. Each skill interviews the founder first, computes in code whatever can be computed, and leaves the business decision to the founder.

One plugin holds nine skills, a tenth that routes between them, and one venture file that all of them read and write. What comes next is listed in [ROADMAP.md](ROADMAP.md).

עברית: [README.he.md](README.he.md)

## The skills

| Skill | What it does | Built from |
| --- | --- | --- |
| [bizdev-cbo](bizdev-cbo/skills/bizdev-cbo/SKILL.md) | The way in. Asks who the main customer is and which stage the venture is at, reads the route from a table and names the skill that comes next | Chapter 1 of the sales guide and the author's routing table |
| [icp-friction](bizdev-cbo/skills/icp-friction/SKILL.md) | The ideal customer profile as a living document: criteria with a source and a date, conversations, the signs a customer gives, and the channels to the first conversations | The author's conversations and notes |
| [direct-sales](bizdev-cbo/skills/direct-sales/SKILL.md) | The state of every lead and its next step, the checks of the direct process, what is due this week, and the effort log | The author's rulings and four of his guides |
| [sales-call](bizdev-cbo/skills/sales-call/SKILL.md) | A lead sheet from research, the BANT questions by customer type, the layout of the call, and a post-mortem with the signs for a fast no as questions | The sales guide and the BANT page |
| [coalition-selling](bizdev-cbo/skills/coalition-selling/SKILL.md) | The map of seven figures behind a deal with an organization, the colour of the deal by fifteen conditions, the objections, and the plan to signature | The coalition selling guide |
| [proof-of-value](bizdev-cbo/skills/proof-of-value/SKILL.md) | The fourteen clauses of the agreement with a design partner in three tiers, how the Proof of Value is run, and a brief for the venture's lawyer | The traffic-light guide |
| [pricing-pincer](bizdev-cbo/skills/pricing-pincer/SKILL.md) | The floor from the full cost, the ceiling from the customer's value, the corridor between them, and what each price leaves the customer and the venture | The Pincer guide |
| [funnel-pipeline](bizdev-cbo/skills/funnel-pipeline/SKILL.md) | The funnel in counts, why leads stop, the channel behind every deal, and the customer acquisition cost by channel | The Classic Funnel model of Dr. Eyal Benjamin |
| [indirect-gtm](bizdev-cbo/skills/indirect-gtm/SKILL.md) | A readiness gate before a distributor, the screening of a partner, twenty agreement clauses in three tiers, a trial plan and the running channel | The indirect go-to-market guide |
| [advisory-board](bizdev-cbo/skills/advisory-board/SKILL.md) | The kind of advisor the most pressing need leads to, what each advisor contributes and what is expected of each, and the guide's three mistakes | The Advisory Board guide |

## The route

A founder who asks where to start meets the routing skill. It asks two questions, and a table turns the two answers into a route:

| Stage of the venture | Small customer | Large customer |
| --- | --- | --- |
| First customers | icp-friction, sales-call, proof-of-value, pricing-pincer | sales-call with research on the lead, coalition-selling, proof-of-value |
| Growth infrastructure | funnel-pipeline, then direct-sales for the fixed process | The same route |
| Growth | funnel-pipeline, pricing-pincer, sales-call | coalition-selling, pricing-pincer, funnel-pipeline, and indirect-gtm when a local party is needed |

- Direct sales comes with every stage, and effort is logged from the first action.
- Indirect go-to-market comes in at any stage, when the customer buys only through a local party or an approved supplier.
- The Advisory Board comes in at any stage, when a door opener or credibility is missing.
- Every route assumes an initial product. With no product there is nothing to sell.

A founder who asks for one thing, a price, a call or an agreement, goes to that skill directly.

## What every skill holds to

- **Interview first.** Questions from a question bank, the mandatory ones first, three at a time, each with its reason.
- **Code before judgement.** Arithmetic, consistency, coverage and sorting by a table are code, and the rules are written as data.
- **The founder decides.** Where an answer depends on the market, the skill shows the picture and asks. It scores no lead, no partner and no advisor, and it picks no price.
- **Guidance, not legal drafting.** For an agreement the skill raises flags and prepares a business brief for the venture's lawyer.
- **Effort from the first action.** Every action is logged with the time it took, so that a fixed process can later be built from what was measured.
- **The author's material only.** Additions from outside sources wait for the author's approval, row by row, and none is in a skill yet.

## How it is built

The model interviews and phrases. Every skill has an engine in Python, standard library only, with its rules, tables and questions in JSON beside it. A skill folder works on its own, because the build copies the shared core into every skill.

One venture file, `venture.json`, is shared. Every skill keeps its own section in it, and all of them share three lists: leads, conversations and the effort log. A lead is entered once and every skill sees it.

In pricing, three roles work through files:

- The **cost role** and the **value role** are blind to each other. Each receives a packet with its own side only, and a gate refuses a hand-off that carries the other side's fields.
- The gate compares every number in a hand-off with the founder's recorded answers. A number the founder did not state as such comes back as a question.
- The **evidence role** is the only one that sees both arms. It says how far the proofs carry each price the founder is weighing. It does not pick one.

The design is described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

<!-- stats:start -->
In numbers, measured by the build:

- 10 skills with 205 engine commands between them.
- 145 interview questions, 51 of them asked before anything is computed.
- 179 rules written as data, where the author can read and change them.
- 7 source guides, with 61 sections accounted for one by one.
- 678 tests.
<!-- stats:end -->

## Install

In Claude Code:

```
/plugin marketplace add Nimrod-Zemel/bizdev-cbo
/plugin install bizdev-cbo@bizdev-cbo
```

Every skill folder under `bizdev-cbo/skills/` also works on its own, on any host that takes a skill folder.

Then ask in your own words, for example: "מאיפה מתחילים עם המכירות?" or "Is 1,500 a month too low?"

## Try the engine without a model

Python 3.9 or newer. Nothing to install.

```
python3 bizdev-cbo/skills/bizdev-cbo/scripts/cbo.py matrix --lang en
python3 bizdev-cbo/skills/bizdev-cbo/scripts/cbo.py approach --lang en
python3 bizdev-cbo/skills/coalition-selling/scripts/coalition.py figures --lang en
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py report --state tests/fixtures/saas.json --lang en
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py corridor --state tests/fixtures/negative.json --lang en
```

Every engine answers `doctor`, a self-check of its code and its data. Exit codes: 0 ok, 1 there are questions for the founder, 2 stop, 10 error.

## What was checked, and what was not

Checked, on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core and the shared tables copied into every skill, the entry scripts, the agents, the numbers above.
- Every section of every guide is accounted for in a skill, and what is quoted from a guide is verbatim.
- The self-check of every engine.
- Mutation tests: every engine and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.

Checked by hand for this version: `claude plugin validate` on the marketplace and on the plugin, and the suite on Python 3.9 to 3.14.

Not checked:

- A full run with a model: the interviews, the hand-over from the routing skill to the others, the three pricing roles as sub-agents and the gate. The pieces are tested one by one; no flow was ever run in a live session.
- Installing the plugin from this repository in Claude Code.
- Founders reading a report, a brief or a plan.
- The scenarios in [evals/](evals/) are written and not run.
- Real cases. Every venture in the tests is invented.
- Windows.

The separation between the cost role and the value role rests on what each role is given and on the shape of what it returns. A role that ignores its instructions and opens the venture file is not stopped. See [SECURITY.md](SECURITY.md).

## Layout

| Path | What it holds |
| --- | --- |
| `bizdev-cbo/` | The plugin: ten skills, and the three pricing roles as agents |
| `bizdev-cbo/skills/` | A folder for every skill: instructions, references, data and the engine |
| `core/` | The code and the tables every skill shares. Copied into each skill by the build |
| `tools/` | Build, guide coverage and mutation testing |
| `tests/` | The test suite and its example ventures |
| `docs/` | Architecture, assumptions awaiting a ruling, the specification, the source guides |
| `evals/` | Scenarios for a run with a model |

Development:

```
python3 tools/build.py                           # copy the core, regenerate entry scripts, agents and numbers
python3 tools/guide.py --check                   # guide coverage
python3 -B -m unittest discover -s tests -t tests
python3 tools/mutate.py                          # mutation tests, several minutes
```

## Sources, licence and rights

The skills are built from the guides of Nimrod Zemel and Dan Launchpad, kept as reading copies under `docs/guides/`, and from the author's rulings. What each skill rests on is in [docs/SOURCES.md](docs/SOURCES.md), and what the build assumed without a ruling is in [docs/ASSUMPTIONS.he.md](docs/ASSUMPTIONS.he.md).

The code is licensed under Apache-2.0, see [LICENSE](LICENSE). The guides under `docs/guides/` are not: all rights reserved, see [docs/guides/README.md](docs/guides/README.md). No third-party code is distributed here, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Prior work this repository learned from is in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).
