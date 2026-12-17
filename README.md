<!-- THIRD-PARTY: founder-skills (page structure, rewritten). See THIRD_PARTY_NOTICES.md. -->
<p align="center">
  <img src="assets/header.png" alt="BizDev CBO. From the first conversation to a signed deal. Skills for early-stage founders." />
</p>

[![CI](https://github.com/Nimrod-Zemel/bizdev-cbo/actions/workflows/ci.yml/badge.svg)](https://github.com/Nimrod-Zemel/bizdev-cbo/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-3FB27F.svg)](https://agentskills.io)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757?logo=claude&logoColor=fff)](https://code.claude.com/docs/en/plugins)
[![Python packages: none](https://img.shields.io/badge/python_packages-none-3FB27F.svg)](SECURITY.md)

**A Chief Business Officer for an early-stage venture, as ten skills: who the customer is, the sales call, the proof, the price, and the way to a signed deal.** By [Nimrod Zemel](https://github.com/Nimrod-Zemel), built on the guides of [Dan Launchpad](https://www.danlaunchpad.co.il/), Tel Aviv University's venture enhancement program, and on the combined knowledge and experience of several managers in the field.

Ask an AI how to sell and it answers before it asks. You get a price it made up, a score for a lead it never met, and a contract clause it has no business writing. These skills work the other way around. They interview first, from a bank of questions. What can be computed is computed in code, with the rules written as data: the floor and the ceiling of a price, the colour of a deal, what an agreement still lacks. And where the answer depends on the market, they show the picture and ask. The founder decides.

It covers five things: the route (where to start, and what comes next), whom to reach and how, the conversation and the organization, proof and price, and two complementary routes, partners and advisors.

Version 0.4.1. The engines are tested on every push. Four short sessions with a model were run on 17 December 2026, and [docs/LIVE_RUN.md](docs/LIVE_RUN.md) says what they showed. A full session with a model is still ahead: [the roadmap](ROADMAP.md) says what is built and what is next.

[עברית: README.he.md](README.he.md)

## What is inside

Ten skills and three agents, in one plugin, and one guest skill. One of the ten is the super agent, which connects the other nine. Every skill is a folder that also works on its own.

**Skills**, in [`bizdev-cbo/skills/`](bizdev-cbo/skills):

- **The super agent** ([`bizdev-cbo`](bizdev-cbo/skills/bizdev-cbo)): where to start, which skill comes next, and what one skill found that another one handles.
- **ICP and market friction** ([`icp-friction`](bizdev-cbo/skills/icp-friction)): the customer profile as a living document, and the signs customers give.
- **Funnel and pipeline** ([`funnel-pipeline`](bizdev-cbo/skills/funnel-pipeline)): where leads stop, and what a customer costs to win in each channel.
- **Sales call** ([`sales-call`](bizdev-cbo/skills/sales-call)): research on the lead, the BANT questions, and the review after the call.
- **Direct sales** ([`direct-sales`](bizdev-cbo/skills/direct-sales)): every lead with its next step, the list for the week, and the effort log.
- **Coalition selling** ([`coalition-selling`](bizdev-cbo/skills/coalition-selling)): the seven figures behind a deal with an organization, and the colour of the deal.
- **Proof of Value** ([`proof-of-value`](bizdev-cbo/skills/proof-of-value)): the agreement with a design partner, clause by clause, and a brief for the lawyer.
- **Pricing pincer** ([`pricing-pincer`](bizdev-cbo/skills/pricing-pincer)): a floor from the cost, a ceiling from the customer's value, and the corridor between them.
- **Indirect go-to-market** ([`indirect-gtm`](bizdev-cbo/skills/indirect-gtm)): the readiness gate before a distributor, screening a partner, and the agreement.
- **Advisory Board** ([`advisory-board`](bizdev-cbo/skills/advisory-board)): the kind of advisor the venture needs now, and what is expected of each.

**Agents**, in [`bizdev-cbo/agents/`](bizdev-cbo/agents). Three roles the pricing skill works through:

- **Cost role** ([`pricing-cost`](bizdev-cbo/agents/pricing-cost.md)): builds the full cost picture. It never sees the customer's value.
- **Value role** ([`pricing-value`](bizdev-cbo/agents/pricing-value.md)): builds the customer's economic value. It never sees the venture's costs.
- **Evidence role** ([`pricing-evidence`](bizdev-cbo/agents/pricing-evidence.md)): reads both, and says how far the proof carries each price.

**A guest skill**, the same folder as in [a repository of its own](https://github.com/Nimrod-Zemel/pilot-agreement-traffic-light). The super agent does not route to it:

- **Traffic-Light Pilot Agreements** ([`pilot-agreement-traffic-light`](bizdev-cbo/skills/pilot-agreement-traffic-light)): a color for every clause of a pilot agreement, with the quote it rests on.

## Contents

- [What is inside](#what-is-inside)
- [What it does](#what-it-does)
  - [The Route](#the-route)
  - [Whom to reach, and how](#whom-to-reach-and-how)
  - [The conversation and the organization](#the-conversation-and-the-organization)
  - [Proof and price](#proof-and-price)
  - [Complementary routes](#complementary-routes)
  - [What every skill holds to](#what-every-skill-holds-to)
- [Getting started](#getting-started)
  - [Claude Code](#claude-code)
  - [Claude: desktop and web](#claude-desktop-and-web)
  - [One skill on its own](#one-skill-on-its-own)
  - [What to expect on your first run](#what-to-expect-on-your-first-run)
- [How it works](#how-it-works)
- [Development](#development)
- [Acknowledgments](#acknowledgments)
- [Contact](#contact)
- [License](#license)

## What it does

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/the-route.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/the-route-light.png">
  <img alt="" src="assets/the-route.png">
</picture>

### The Route

Where to start, and what comes next. For a founder who asks about sales as a whole and not about one thing. The skill: `bizdev-cbo`, the super agent. Every other skill ends by sending you back to it.

**What it does:**
- Asks two questions: who the main customer is, a small customer or a large organization, and which stage the venture is at
- Reads the route from a table, never from an impression: the skills in order, and what each one is for at that point
- Names the next step: the first skill on the route that has nothing in the venture file yet
- Adds a complementary route at any stage: a customer who buys only through a local party, a missing door opener, missing credibility
- Picks up what one skill found that another one handles, and asks you whether to go there: a negative price corridor leads back to the customer profile, a sign of willingness to pay leads to a Proof of Value
- Reads out what the sales guide says about your kind of customer and your stage, line by line
- Takes your word for the stage. It does not detect it, and it does not move you to another one

**What to provide:** Two answers, and whether there is a product a customer can try. With no product there is nothing to sell yet, and the skill says so.

**What you get back:** The name of the route, its steps in order, the one that comes next, what the other skills referred onward, and what the venture file already holds. The order is a proposal. You may start anywhere.

**Example prompts:**
- "We have a first product and no customers. Where do we start?"
- "Three design partners are running. What comes next?"
- "What does our venture file already hold?"

| Stage of the venture | Small customer | Large customer |
| --- | --- | --- |
| First customers | icp-friction, sales-call, proof-of-value, pricing-pincer | sales-call with research on the lead, coalition-selling, proof-of-value |
| Growth infrastructure | funnel-pipeline, then direct-sales for the fixed process | The same route |
| Growth | funnel-pipeline, pricing-pincer, sales-call | coalition-selling, pricing-pincer, funnel-pipeline, and indirect-gtm when a local party is needed |

Direct sales comes with every stage. A founder who asks for one thing, a price, a call or an agreement, goes to that skill directly.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/whom-to-reach.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/whom-to-reach-light.png">
  <img alt="" src="assets/whom-to-reach.png">
</picture>

### Whom to reach, and how

Who the customer is, how the first conversations are reached, and where leads stop on the way to a deal. The skills: `icp-friction` and `funnel-pipeline`.

**What it does:**
- **The customer profile** is kept as a living document. Every criterion carries its source and its date, and one that rests on an assumption stays a hypothesis until conversations support it
- Records every conversation with what the customer did, and counts the signs in four currencies: time, resources, reputation and money. Words are not a sign
- Holds the channels to the first conversations, the founders' own network first, with the people and the next step in each
- **The funnel** is shown in counts, "3 of the 12 that reached it", and never as a percentage alone
- Records why a lead stopped, in your words, and traces every closed deal back to the channel that brought it
- Works out what a customer costs to win, by channel, with the founders' time in it, and holds it against the lifetime value you state

**What to provide:** What you know about the customer and where it comes from. After every conversation, what was said and what the customer did. For the funnel, your leads and what an hour of a founder is worth to you.

**What you get back:** The profile as a page, with the criteria no conversation supports yet. The signs each lead gave. The funnel, the reasons leads stopped, and the cost of each channel. The skill does not rule what the profile is, and it sets no threshold for a good ratio.

**Example prompts:**
- "Who is our customer? We have a product and have not sold yet."
- "I just talked to a head of claims at an insurer. Update the profile."
- "Where do our leads drop, and which channel brings the deals?"

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/the-conversation.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/the-conversation-light.png">
  <img alt="" src="assets/the-conversation.png">
</picture>

### The conversation and the organization

The call itself, the pipeline around it, and everyone inside a large customer who has to say yes. The skills: `sales-call`, `direct-sales` and `coalition-selling`.

**What it does:**
- **Before a call** it builds a lead sheet from research. Every line is a fact with its source or a hypothesis, and a guess is never written as a fact
- Picks the BANT questions for a small customer or for a large organization, and lays out the call in both orders: discovery first, or a short pitch first
- **After a call** it files the four letters from what the customer said. A letter with no evidence stays empty
- Shows the signs for a fast no as questions to check. It scores no lead and drops none
- **The pipeline** holds every lead with its next step and date, what is due this week, and a log of the effort every action took
- Moves no lead into a Proof of Value without a success measure and an end date, and counts a deal only on a signature or a payment
- **The coalition map** holds seven figures behind a deal with an organization, a stance from 1 to 5 for each, and the rows nobody has filled
- Sets the colour of the deal, green, yellow or red, by the guide's fifteen conditions and never by how a meeting felt
- Files objections by figure and type, and follows the plan to signature

**What to provide:** The lead and what you know about it. After a call, a summary or a transcript. For an organization, who you met and what each of them did.

**What you get back:** A lead sheet and a preparation sheet before the call. After it, a post-mortem with a next step and a date. The list for the week. For a large deal, the map and the colour of the deal.

**Example prompts:**
- "Prepare me for a discovery call with the CTO of an insurer on Thursday."
- "The meeting went great. Here is the summary. Is this deal real?"
- "What is due this week, and where did our time go?"

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/proof-and-price.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/proof-and-price-light.png">
  <img alt="" src="assets/proof-and-price.png">
</picture>

### Proof and price

The step between the first willingness to try and a deal, and the price of both. The skills: `proof-of-value` and `pricing-pincer`.

**What it does:**
- **The agreement** with a design partner is checked clause by clause: fourteen clauses in three tiers, must, wanted and jackpot
- Flags what is missing in running the Proof of Value: an agreed success measure, an end date, a champion, data and a team member at the customer, and the business step that follows
- Prepares a business brief for the venture's lawyer. It words no contract clause
- **The price** is found between two arms: the floor, from the full cost and the margin common in the domain, and the ceiling, from the customer's economic value against their next best alternative
- Shows the corridor, and what each price you are weighing leaves the customer and the venture. It does not pick the price
- Works through three roles. Cost and value never see each other's side, and a third reads both and says how far the proof carries each price
- Stops on a negative corridor. When the ceiling is below the floor, the question is the customer profile and the fit, not the price

**What to provide:** What was agreed with the customer, or the draft. For the price, your costs under your own names, the customer's numbers with the source of each, and the prices you are weighing.

**What you get back:** The clauses by status, and a brief for the lawyer. A pricing report for you, with the floor in it, and a separate page for the customer that holds their value and never your costs.

**Example prompts:**
- "What should a pilot agreement with a design partner hold?"
- "Is 1,500 a month too low?"
- "They want the pilot for free. What does that cost us?"

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/side-routes.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/side-routes-light.png">
  <img alt="" src="assets/side-routes.png">
</picture>

### Complementary routes

Two routes that come in at any stage: selling through a partner, and building an Advisory Board. The skills: `indirect-gtm` and `advisory-board`.

**What it does:**
- **Before a distributor** there is a readiness gate of six items, and the guide asks for all of them. When the gate is closed the skill says so, and says what is missing
- Narrows the kind of partner by three questions, and screens a distributor, an agent or a finder with a scorecard and a catalog test. No score and no verdict
- Checks twenty agreement clauses in three tiers, plans a 90-day trial, and follows a running channel by its activity
- Returns a stop on a payment in a third country or an unusual commission, and sends you to the venture's lawyer
- **The Advisory Board** starts from the need: the management challenge, the business breakthrough or building trust. The need picks the kind of advisor: a CEO Mentor, a Rainmaker or a Domain Expert
- Keeps for every advisor what they contribute and what is expected of them, in terms that can be checked
- Checks the guide's three mistakes: big names with little contribution, undefined expectations, and a board too big too soon

**What to provide:** For a partner, what you have sold yourselves and what you saw of the partner. For advisors, what the venture needs most right now.

**What you get back:** The gate, item by item. The red flags and the open questions about a partner, and a brief for the lawyer. The kind of advisor to look for, with the guide's hours and equity as a reference point and not a rule.

**Example prompts:**
- "A distributor in Germany wants exclusivity. Should we sign?"
- "Our signed partner is not selling. Why?"
- "Whom should we bring as our first advisor?"

Every prompt works in Hebrew too: "מאיפה מתחילים עם המכירות?"

### What every skill holds to

- **Interview first.** Questions from a bank, the mandatory ones first, three at a time, each with its reason.
- **Code before judgement.** Arithmetic, consistency, coverage and sorting by a table are code, and the rules are written as data.
- **The founder decides.** No score for a lead, a partner or an advisor, and no price picked.
- **Guidance, not legal drafting.** For an agreement the skill raises flags and prepares a brief for the venture's lawyer.
- **Effort from the first action.** Every action is logged with the time it took, so that a fixed process can be built later from what was measured.
- **One venture file.** Every skill reads and writes the same `venture.json`. A lead is entered once and every skill sees it.

> The agent's own instructions are in [`bizdev-cbo/skills/`](bizdev-cbo/skills), one `SKILL.md` for each skill, for whoever is curious.

## Getting started

### Claude Code

```text
/plugin marketplace add Nimrod-Zemel/bizdev-cbo
/plugin install bizdev-cbo@bizdev-cbo
```

It needs Python 3.9 or newer. There are no packages to install.

### Claude: desktop and web

There is no release file yet. Build the plugin file from a clone:

```bash
git clone https://github.com/Nimrod-Zemel/bizdev-cbo
cd bizdev-cbo/bizdev-cbo
zip -r ../../bizdev-cbo.plugin .
```

It writes `bizdev-cbo.plugin` next to the clone. Install that file in Claude as a plugin. The engines need code execution to be on.

### One skill on its own

Every folder under [`bizdev-cbo/skills/`](bizdev-cbo/skills) is also a plain skill in the open [Agent Skills](https://agentskills.io) format, with its engine and its data inside it. Copy one into any agent that loads skills and runs Python. It is built for Claude and has not been tried in other agents yet.

### What to expect on your first run

- **Ask in your own words.** "Where do we start with sales?" goes to the route. A request for one thing, a price, a call or an agreement, goes straight to its skill. Hebrew or English.
- **Name it if it stays quiet.** If the agent answers from general knowledge, say "use the pricing-pincer skill", or whichever one you need.
- **It asks before it answers.** At most three questions a round, the mandatory ones first, each with its reason.
- **It keeps a file.** What you tell it goes into `venture.json` in your working folder: costs, leads, what was said in conversations. Keep that file out of a public repository.
- **It does not decide for you.** It shows the picture and asks. Every result ends with what the code checked and what nobody verified.

## How it works

| The model | The code |
|---|---|
| Interviews you, in your language | Picks the next questions: the mandatory ones first, three a round |
| Researches a lead, and reads what you paste as data | Keeps the venture file: leads, conversations, the effort log, and a section for every skill |
| Hands over to the skill the table names | Reads the route from a table, by your two answers |
| Asks you whether to follow what one skill found for another | Keeps that finding in the venture file, and reads the skill for it from a table |
| Phrases the answer, and states no number of its own | Does the arithmetic in exact decimals: the floor, the ceiling, the corridor, the cost of a channel |
| Asks you about what the code flagged | Runs the rules, written as data: what is missing, what contradicts, what stops |

Every skill has an engine in Python, standard library only, with its rules, tables and questions in JSON beside it. The skills never call each other. They meet in the venture file. When one of them finds something another one handles, it leaves a referral there, and the super agent turns it into a question for you. In pricing, the cost role and the value role each get a packet with their own side only, and a gate compares every number they hand back with what you said. A number you did not state comes back as a question.

<details>
<summary><b>See what the engine actually prints</b></summary>

The pricing report for Claimly, an invented venture from the tests, as the code prints it. No model wrote a word of it.

```console
$ python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py report --state tests/fixtures/saas.json --lang en
# Pricing pincer: where things stand

- Venture: Claimly
- Currency: USD
- Pricing basis: per customer, per month

## The lower arm: the cost picture

| Group | Component | Arithmetic | Amount in basis |
| --- | --- | --- | --- |
| Product usage | Cloud and inference | 180 | 180 |
| Onboarding and customization | Implementation | 4800 / 24 | 200 |
| Customer acquisition | Travel and events | 3600 / 24 | 150 |
| Founder time | Founder selling hours | 6000 / 24 | 250 |
| Ongoing maintenance | Monthly upkeep | 20 | 20 |

- Full cost: 800
- Target margin: 60%
- Floor: 2,000

## The upper arm: value to the customer

The customer's alternative: Manual triage by two analysts

| Kind | Component | Source of the number | Annual value |
| --- | --- | --- | --- |
| Direct savings | Analyst hours saved | The customer's own number | 90,000 |
| Revenue impact | Faster claim cycle | The venture's estimate | 30,000 |
| Risk reduction | Regulatory fine avoided | Third-party source | 24,000 |
| Strategic value | Data advantage | The venture's estimate | - |

- Ceiling, all value: 12,000
- Ceiling, proven value only: 7,500

## The corridor

Positive corridor: from 2,000 to 12,000. The gap: 10,000.

There is no rule for the share of value captured. A significant share stays with the customer as their ROI, and the balance point comes from the floor, the ceiling and the customer's sensitivity to savings.

- What pulls the price up in the corridor: Differentiation, Urgency, A strong champion, Proof, A customer who is sensitive to every unit of saving
- What pulls it down in the corridor: No references, Cheap alternatives exist

## The prices you are weighing

| Price | Position | Customer keeps | Value to price | Share of value | Margin on full cost | Already signed at this level |
| --- | --- | --- | --- | --- | --- | --- |
| 1,500 | below the floor | 10,500 | x8 | 12.5% | 46.7% | yes |
| 3,000 | inside the corridor | 9,000 | x4 | 25% | 73.3% | no |

In investor terms: gross margin on delivery cost only, at price 3,000: 86.7%

## What customers said about price

- Recorded conversations: 2
- Expected to pay: from 2,000 to 2,500
- Too cheap to trust: 800
- Too expensive: 5,000

## The evidence

- The highest price already signed or paid: 1,500
- Value components without evidence: Regulatory fine avoided

## What was computed and what was not checked

- Computed in code: full cost, floor, ceiling, corridor, price table
- Not checked: whether the numbers you gave are right, the competitors, and your leverage with the customer. The price is your decision.
```

</details>

<!-- stats:start -->
In numbers, measured by the build:

- 10 skills with 205 engine commands between them.
- 145 interview questions, 51 of them asked before anything is computed.
- 183 rules written as data, where the author can read and change them.
- 7 source guides, with 61 sections accounted for one by one.
- 768 tests.
<!-- stats:end -->

The design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). What each skill rests on: [docs/SOURCES.md](docs/SOURCES.md). What the engines do with your files, and their limits: [SECURITY.md](SECURITY.md). What was checked for each version, and what was not: [CHANGELOG.md](CHANGELOG.md).

## Development

Nothing to install. Python 3.9 or newer is enough.

```bash
git clone https://github.com/Nimrod-Zemel/bizdev-cbo.git
cd bizdev-cbo
python3 tools/build.py                              # copy the core into every skill, write the entry scripts, the agents and the numbers
python3 tools/guide.py --check                      # every section of every guide has its place in a skill
python3 -B -m unittest discover -s tests -t tests   # the test suite
```

Most changes are a change to a rule or to a question, and those are JSON:

1. Edit a table under `bizdev-cbo/skills/<name>/data/`, or a shared one under `core/`.
2. Run the three commands.
3. Commit. CI repeats them on Linux and on macOS, with Python 3.9 and with Python 3.13, runs the self-check of every engine, and runs the mutation tests.

An engine runs without a model:

```bash
python3 bizdev-cbo/skills/bizdev-cbo/scripts/cbo.py matrix --lang en
python3 bizdev-cbo/skills/coalition-selling/scripts/coalition.py figures --lang en
python3 bizdev-cbo/skills/pricing-pincer/scripts/pincer.py corridor --state tests/fixtures/negative.json --lang en
```

```text
bizdev-cbo/                 the plugin
  skills/<name>/            ten skills, each a folder that works on its own
    SKILL.md                the flow, as the model reads it
    data/                   the rules, the tables and the question bank, as JSON
    scripts/                the engine, standard library only
    references/             the method in one page
  agents/                   the three pricing roles, generated
core/                       the code and the tables every skill shares, copied in by the build
tools/                      build, guide coverage, mutation tests, the picture generator
tests/                      unittest suite, and invented example ventures
evals/                      scenarios for a run with a model, written and not run
docs/                       architecture, sources, assumptions, specification, releasing, sessions with a model
docs/guides/                reading copies of the guides, all rights reserved
assets/                     the pictures of this page and their SVG sources
licenses/                   the license text of every source, unmodified
```

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/RELEASING.md](docs/RELEASING.md), [ROADMAP.md](ROADMAP.md).

## Acknowledgments

Each credit is for what actually came from where. Adapted material, with its commit and license text, is in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Ideas are in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

- **[Dan Launchpad](https://www.danlaunchpad.co.il/)**, Tel Aviv University. The guides the skills are built on: sales, BANT, coalition selling, the traffic light of an agreement with a design partner, the Pincer, indirect go-to-market and the Advisory Board.
- **Dr. Eyal Benjamin.** The Classic Funnel model that `funnel-pipeline` follows, from his lecture slide. The slide is his, and it is not kept here.
- **[lool ventures](https://github.com/lool-ventures/founder-skills)**, founder-skills. The structure of this page, and the hand-off pattern of the pricing roles: a role writes to a file, and a script checks the file before it is used.

## Contact

- **A rule that is wrong, and bugs:** [GitHub Issues](https://github.com/Nimrod-Zemel/bizdev-cbo/issues)
- **Security problems:** how to report one is in [SECURITY.md](SECURITY.md)
- **Dan Launchpad:** [danlaunchpad.co.il](https://www.danlaunchpad.co.il/)

## License

[Apache 2.0](LICENSE) for the code and the documentation. The guides under [`docs/guides/`](docs/guides/README.md) are not open source: all rights reserved.
