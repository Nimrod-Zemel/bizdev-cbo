# bizdev-cbo

Business development skills for early-stage founders, built from Dan Launchpad's guides. Each skill interviews the founder first, computes in code whatever can be computed, and leaves the business decision to the founder.

The repository holds the shared core, nine skills and the skill that routes between them: `pricing-pincer`, `icp-friction`, `direct-sales`, `sales-call`, `coalition-selling`, `proof-of-value`, `funnel-pipeline`, `indirect-gtm`, `advisory-board`, and `bizdev-cbo`, the way in. What comes next is listed in [ROADMAP.md](ROADMAP.md).

עברית: [README.he.md](README.he.md)

## pricing-pincer

A pricing coach built on the Pincer method. A price is found between two arms: the venture's full cost plus the margin common in its domain (the floor), and the customer's economic value against their next best alternative (the ceiling).

What it does:

- Interviews the founder from a question bank: mandatory questions first, three at a time, each with its reason.
- Builds the full cost picture, component by component in the founder's own words, and derives the floor. Hardware, lease and hardware as a service are covered.
- Builds the customer's value in the customer's numbers, marks where every number comes from, and derives the ceiling on all value and on proven value.
- Shows the corridor, and for every price the founder is weighing: what stays with the customer, what stays with the venture, and whether a price that high was ever signed.
- Checks a pilot: the cash it takes while it runs, the runway before and after, and the three conditions for a free or symbolic pilot.
- Writes two documents: a report for the founder, and a one-page value equation for the customer that never holds the venture's costs or the floor.

What it does not do, by decision:

- It does not pick the price. It shows the picture and the founder decides.
- It gives no rule and no numeric range for the share of value to capture.
- It hands out no ready-made sheet. The founder builds their own calculation; the engine checks it.
- It does not discuss a price in a negative corridor. It stops and returns to diagnosis.
- It does not draft contract clauses.
- It does not verify that the numbers the founder gave are true.

### How it is built

The model interviews and phrases. The arithmetic is Python, standard library only, with exact decimal numbers.

Three roles work through files:

- The **cost role** and the **value role** are blind to each other. Each receives a packet with its own side only, and a gate refuses a hand-off that carries the other side's fields.
- The gate compares every number in a hand-off with the founder's recorded answers. A number the founder did not state as such comes back as a question.
- The **evidence role** is the only one that sees both arms. It says how far the proofs carry each price the founder is weighing. It does not pick one.

<!-- stats:start -->
In numbers, measured by the build:

- 50 interview questions: 16 mandatory, 13 for hardware.
- 16 cost groups, 10 of them for hardware.
- 23 engine commands.
- 676 tests.
<!-- stats:end -->

## Install

In Claude Code:

```
/plugin marketplace add Nimrod-Zemel/bizdev-cbo
/plugin install bizdev-cbo@bizdev-cbo
```

The skill folder `bizdev-cbo/skills/pricing-pincer` also works on its own, on any host that takes a skill folder.

Then ask in your own words, for example: "איך לתמחר את הפיילוט?" or "Is 1,500 a month too low?"

## Try the engine without a model

Python 3.9 or newer. Nothing to install.

```
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py doctor
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py report --state tests/fixtures/saas.json --lang en
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py equation --state tests/fixtures/saas.json --price 3000 --lang en
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py corridor --state tests/fixtures/negative.json --lang en
```

Exit codes: 0 ok, 1 there are questions for the founder, 2 stop, 10 error.

## What was checked, and what was not

Checked, on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core copied into the skill, the agents, the numbers above.
- Every section of the guide is accounted for in the skill, and the question lists quoted from it are verbatim.
- Mutation tests: the arithmetic, the gate and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.

Checked by hand for this version: `claude plugin validate` on the marketplace and on the plugin, and the suite on Python 3.9 to 3.14.

Not checked:

- A full run with a model: the interview, the three roles as sub-agents, the gate. The pieces are tested one by one; the flow as a whole was never run in a live session.
- Installing the plugin from this repository in Claude Code.
- Founders reading the report and the customer page.
- The scenarios in [evals/](evals/) are written and not run.
- Windows.

The separation between the cost role and the value role rests on what each role is given and on the shape of what it returns. A role that ignores its instructions and opens the venture file is not stopped. See [SECURITY.md](SECURITY.md).

## Layout

| Path | What it holds |
| --- | --- |
| `bizdev-cbo/` | The plugin: skills and agents |
| `bizdev-cbo/skills/pricing-pincer/` | The skill: instructions, references, data and the engine |
| `core/bizdev_core/` | Code every skill shares. Copied into each skill by the build |
| `tools/` | Build, guide coverage and mutation testing |
| `tests/` | The test suite and its example ventures |
| `docs/` | Architecture, assumptions awaiting a ruling, the specification, the source guides |
| `evals/` | Scenarios for a run with a model |

Development:

```
python3 tools/build.py                           # copy the core, regenerate agents and numbers
python3 tools/guide.py --check                   # guide coverage
python3 -B -m unittest discover -s tests -t tests
python3 tools/mutate.py                          # mutation tests, a few minutes
```

## Sources, licence and rights

The method is from "Pricing - The Pincer Movement", a guide by Nimrod Zemel and Dan Launchpad, with the decisions recorded in [docs/ASSUMPTIONS.he.md](docs/ASSUMPTIONS.he.md).

The code is licensed under Apache-2.0, see [LICENSE](LICENSE). The guides under `docs/guides/` are not: all rights reserved, see [docs/guides/README.md](docs/guides/README.md). No third-party code is distributed here, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Prior work this repository learned from is in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).
