# Changelog

## 0.4.1 (2026-12-17)

What four short sessions with a model showed, fixed. `docs/LIVE_RUN.md` is the record of the sessions: how they were run, what they showed and what they do not show. The sessions ran on the ten skills of version 0.3.0. The guest skill of version 0.4.0 was not part of them, and its folder is not changed here.

### Each of the ten skills

- Says that `interview` runs before a venture file exists, so the first questions do not wait for the founder's word on where the file goes, and that the question about the file never takes the place of one of the engine's questions.
- Says that the commands and what they print are the whole interface: a field or a value a command does not take is refused, and the message lists what it does take. In the first sessions the model read the source and the data files to learn both.

### Pricing

- Says that the answers to the diagnosis of a negative corridor are a conversation that no command records, and that the work on the profile belongs to another skill.

### Referrals

- What the super agent writes to the venture file is no longer noted on the other skills' referrals as a visit. No referral points to the super agent.

### Checked, and not checked

Checked on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core and the shared tables copied into every skill, the entry scripts, the agents, and the numbers in the READMEs.
- Every section of every guide is accounted for in a skill, and what is quoted from a guide is verbatim.
- The self-check of every engine.
- Mutation tests: every engine and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.
- Every twin is the folder its lock records: a change to a guest skill that is made here only fails the tests.
- The two sides of a referral agree: every row of the super agent's table is a finding the skill it comes from really refers, and every finding a skill refers is in the table.
- What each of the ten skills now says of its engine is true of it: the interview runs with no venture file, and a wrong field or value is refused with the list of the right ones.

Checked by hand for this version: `claude plugin validate` on the marketplace and on the plugin, the suite on Python 3.9 to 3.14, and the four sessions with a model. In them a model played the host on a copy of the plugin folder, and the builder wrote the founder's side.

Not checked:

- A full run with a model through the installed plugin: a whole route from end to end, the three pricing roles as sub-agents and the gate. The sessions that were run covered the way in, three hand-overs, the way back to the super agent and two referrals, with one model that was handed the list of skills.
- The guest skill with a model, and the guest skill against the copy in its own repository for this version. Its folder was not touched, and the lock agrees.
- Installing the plugin from this repository, in Claude Code or as a plugin file.
- Founders reading a report, a brief or a plan.
- The scenarios in `evals/` are written and not run.
- Real cases. Every venture in the tests is invented.
- Windows.

## 0.4.0 (2026-12-17)

A guest skill joins the package: Traffic-Light Pilot Agreements, the twin of a folder in a repository of its own.

### The guest skill

- `pilot-agreement-traffic-light` reads a pilot agreement against the fourteen clauses of the traffic-light guide and puts a color on each, with the quote from the text that the color rests on. It gives a negotiation list, a comparison between two drafts and a business page for the lawyer. Every color is a recommendation, and the founder decides.
- By the author's decision of 17 December 2026 the skill lives in two places: in [a repository of its own](https://github.com/Nimrod-Zemel/pilot-agreement-traffic-light), for founders who want this one skill, and here, for founders who want all of them. The folder here is the same folder, file for file, and every change is made in both.
- It is a guest: it is not built on the shared core, it keeps one file per agreement and does not read the venture file, and the super agent does not route to it. Its tests, its mutation run and its behavior cases are in its own repository.
- `proof-of-value` names it in its boundaries: a color for every clause of a draft is the guest's work.

### The twin check

- `tools/build.py` names the guest in `TWINS`, and `tools/twins.json` records its repository and the fingerprint of its folder.
- `tools/twin.py` checks the folder against the lock, compares it with the copy in its own repository, and records a new fingerprint after a change that was made in both places.
- The repository of the guest compares the two folders in a workflow of its own, on every push there and once a week.

### Checked, and not checked

Checked on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core and the shared tables copied into every skill, the entry scripts, the agents, and the numbers in the READMEs.
- Every section of every guide is accounted for in a skill, and what is quoted from a guide is verbatim.
- The self-check of every engine.
- Mutation tests: every engine and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.
- Every twin is the folder its lock records: a change to a guest skill that is made here only fails the tests.
- The two sides of a referral agree: every row of the super agent's table is a finding the skill it comes from really refers, and every finding a skill refers is in the table.

Checked by hand for this version: the suite on Python 3.11, 3.12 and 3.13, and the guest skill against the copy in its own repository, file by file. `claude plugin validate` was not run for this version.

Not checked:

- A full run with a model: the interviews, the hand-over from the super agent to the others and back, the three pricing roles as sub-agents and the gate. The pieces are tested one by one. No flow was ever run in a live session. In particular, nothing shows yet that a model puts a referral to the founder as it is worded, or that it goes back to the super agent when a skill is done.
- Installing the plugin from this repository, in Claude Code or as a plugin file.
- Founders reading a report, a brief or a plan.
- The scenarios in `evals/` are written and not run.
- Real cases. Every venture in the tests is invented.
- Windows.

## 0.3.0 (2026-12-17)

The skills are connected. A skill that finds something another skill handles records it in the venture file, the super agent turns it into a question for the founder, and every skill ends by sending the founder back to the super agent.

### The super agent

- `bizdev-cbo`, called the routing skill until now, is called the super agent, by the author's ruling of 17 December 2026. It is still a skill: it runs in the main conversation and hands over to the others.
- A new table in it, `referrals`, maps a skill and one of its findings to the skill that handles that finding. It has twelve rows, each with its reason in Hebrew and in English. The rows are a proposal and wait for the author's ruling. `docs/ASSUMPTIONS.he.md` lists them.
- `route` and `status` list the referrals that apply to the venture, and `matrix` shows the whole table beside the routes.
- For every referral, `route` raises a question for the founder. Once the skill a referral points to has written the venture file, the question becomes a note. A referral never changes the next step of the route.

### Referrals

- A new module of the shared core, `referrals`. After every command that writes, what a skill refers onward is replaced by what holds now, and the skill's visit is noted on what the other skills referred.
- Six skills refer onward, and each names the findings in a `refers` table in its own data. Pricing: a negative corridor, and a corridor that rests on unproven value. ICP and market friction: a lead that gave a sign. Direct sales: a Proof of Value with no measure or no end date, and a free one that pricing has not recorded. Proof of Value: a champion who cannot reach the money. The funnel: a channel that costs more than the lifetime value. Indirect go-to-market: an item of the gate that is closed.
- The venture file has a new part, `referrals`. A file whose referrals cannot be read is refused, like any other part that is not well formed.

### The way back

- Each of the nine skills ends with one section, worded the same in all of them, that sends the founder back to the super agent when the skill's part is done.

### Checked, and not checked

Checked on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core and the shared tables copied into every skill, the entry scripts, the agents, and the numbers in the READMEs.
- Every section of every guide is accounted for in a skill, and what is quoted from a guide is verbatim.
- The self-check of every engine.
- Mutation tests: every engine and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.
- The two sides of a referral agree: every row of the super agent's table is a finding the skill it comes from really refers, and every finding a skill refers is in the table.

Checked by hand for this version: `claude plugin validate` on the marketplace and on the plugin, and the suite on Python 3.9 to 3.14.

Not checked:

- A full run with a model: the interviews, the hand-over from the super agent to the others and back, the three pricing roles as sub-agents and the gate. The pieces are tested one by one. No flow was ever run in a live session. In particular, nothing shows yet that a model puts a referral to the founder as it is worded, or that it goes back to the super agent when a skill is done.
- Installing the plugin from this repository, in Claude Code or as a plugin file.
- Founders reading a report, a brief or a plan.
- The scenarios in `evals/` are written and not run.
- Real cases. Every venture in the tests is invented.
- Windows.

## 0.2.1 (2026-12-01)

Documentation, and the wording of sources. No engine code changed.

### The READMEs

- Rebuilt in the page design of the author's other repositories: a header picture, a strip for the route and for each of the four lanes, one block for each under the same four labels, getting started, how it works, development, acknowledgments and contact. `README.he.md` mirrors `README.md` line for line.
- `tools/make_assets.py` draws the pictures. The SVG sources are in `assets/src/`, and a test compares them with what the tool draws. The rendered files are in `assets/`.
- The page structure is credited where it came from: a marker line at the top of both READMEs, an entry in `THIRD_PARTY_NOTICES.md`, and the license text in `licenses/`.
- The report shown in the READMEs is the pricing engine's own output for an example venture. A test compares the two.
- The lists of what was checked and what was not moved from the README to this file.

### Sources

- What does not come from a written guide is named as the combined knowledge and experience of several managers in the field: in the READMEs, in `docs/SOURCES.md`, and in the source lines of `direct-sales` and `icp-friction`.
- In `direct-sales`, seven rules of conduct show that source beside them.

### Checked, and not checked

Checked on every push:

- The test suite, on Linux and on macOS, with Python 3.9 and with Python 3.13.
- Every generated file is fresh: the shared core and the shared tables copied into every skill, the entry scripts, the agents, and the numbers in the READMEs.
- Every section of every guide is accounted for in a skill, and what is quoted from a guide is verbatim.
- The self-check of every engine.
- Mutation tests: every engine and the shared core are changed in one small way at a time, and a test must notice. The changes that make no real difference are listed, with the reason, in `tools/mutants_accepted.json`.

Checked by hand for this version: `claude plugin validate` on the marketplace and on the plugin, and the suite on Python 3.9 to 3.14.

Not checked:

- A full run with a model: the interviews, the hand-over from the routing skill to the others, the three pricing roles as sub-agents and the gate. The pieces are tested one by one. No flow was ever run in a live session.
- Installing the plugin from this repository, in Claude Code or as a plugin file.
- Founders reading a report, a brief or a plan.
- The scenarios in `evals/` are written and not run.
- Real cases. Every venture in the tests is invented.
- Windows.
- The page as GitHub renders it, in dark and in light. The pictures were looked at as files.

## 0.2.0 (2026-11-30)

The whole plugin: nine skills, the skill that routes between them, and the ground they share. Everything is built from the author's own guides and rulings. Additions from outside sources wait for his approval and none is in a skill.

### The routing skill

- `bizdev-cbo`: the way into the plugin. It asks who the main customer is and which stage the venture is at, and reads the route from a table: the skills in order, what each is for at that point, and the first one with nothing in the venture file yet. Three side routes apply at any stage: a customer who buys only through a local party, a missing door opener and missing credibility. The engine picks by the table, never detects the stage, and with no initial product it asks and does not refuse.
- The first chapter of the sales guide, the approach by the kind of customer and by the stage of the venture, is held line by line and checked against the guide.
- The self-check of the routing table fails when a situation has no route or two, when a route names a skill that is not listed, and when a listed skill is on no route.

### Eight skills

- `icp-friction`: the customer profile as a living document. Every criterion with its source and date, every conversation with what the customer did, the signs by currency, and the channels to the first conversations with the people and the next step in each.
- `direct-sales`: the state of every lead and its next step, the checks of the direct process, what is due this week, the effort log summed every way, and the stage paths that repeated across deals. A lead does not move into a Proof of Value without a success measure and an end date. Twenty-two rules of conduct, each with its source in the author's guides and rulings.
- `sales-call`: a lead sheet built from research, every line a fact with a source or a hypothesis. The BANT questions by customer type, the structure of the call, a post-mortem by the four letters, what the customer actually gave, and the signs for a fast no as questions. It never scores a lead and never drops one.
- `coalition-selling`: a map of seven figures for every deal with an organization, each with a stance from 1 to 5. The colour of the deal is set by the guide's fifteen conditions, held as data, and never by how a meeting felt. Level 5 counts only with a currency recorded. Objections are filed by figure and type, the third return of one is flagged, and the Mutual Action Plan is followed to signature.
- `proof-of-value`: the fourteen clauses of the traffic-light guide in three tiers, the flags on how a Proof of Value is run, and a business brief for the venture's lawyer that holds no contract wording.
- `funnel-pipeline`: the funnel in counts and never a percentage alone, the stopped leads by reason, every deal traced back to its channel, and the cost of acquiring a customer by channel with the founders' time in it, held against the lifetime value the founder states.
- `indirect-gtm`: the readiness gate of six items before approaching a distributor, the kind of partner by three questions, a scorecard and a catalog test with no score and no verdict, the twenty agreement clauses in three tiers with a brief for the venture's lawyer, a 90-day trial plan, and the numbers of a running channel. A payment in a third country or an unusual commission returns a stop.
- `advisory-board`: the kind of advisor the core need leads to, the list of advisors with a contribution and measurable expectations for each, the guide's three mistakes, and the guide's hours and equity as a reference point and not a rule.

### The shared core and the venture file

- The shared core gains three modules. `rules` evaluates rule tables written in JSON. `ledger` holds leads, conversations and the effort log, which every skill shares. `kit` is the command line every skill after pricing runs on.
- The venture file gains three shared lists: leads, conversations and actions. A venture file written by 0.1.0 is read as it is.
- `core/shared.json` holds the tables every skill must name the same way: stages, phases, channels, stop reasons and what a deal rests on.
- Rules can compare one field of a record with another, so a founder's own number can be the limit a check uses.
- Table rows can carry their own conditions, checked like the rule tables. The traffic light of a deal, the readiness gate, the reasons for going indirect and the routes are written that way.
- A lead can be marked as beyond what this version covers: a government body, a defense customer or an organization of more than 5,000 employees. Every skill notes it and goes on.
- A lead can name the customer that referred it.
- Channels have a short name and a one-line description. Offset points to the skill that holds its content.

### Tools and tests

- The build writes the entry script of every skill from one template, and copies the shared tables into each skill.
- The numbers in the READMEs are measured over all the skills.
- Mutation testing checks every file against the tests that are about it, and runs on several copies at once.
- The guide checker reads a guide that came from a page or a PDF, and a guide that feeds more than one skill.
- A test reads the frontmatter of every skill and role the way a strict YAML parser does. The description of `advisory-board` held a colon followed by a space, which such a parser refuses, and was reworded.
- Scenarios for a run with a model are written for every skill. None was run.

### Guides and documentation

- Reading copies of the sales guide, the BANT page, the traffic-light guide, the coalition selling guide in Hebrew and English, the indirect go-to-market guide and the Advisory Board guide, each with a coverage map.
- The READMEs describe the whole plugin. The architecture, the sources and the assumptions awaiting a ruling cover every skill.
- Nine skills. Direct sales is a skill of its own, beside the sales call and coalition selling.
- The owner states that all consents to publish the guides are in place. The repository is public.
- Hebrew documents use one term for the advisory board, the one the owner writes.
- Credit to Dr. Eyal Benjamin for the funnel model.

## 0.1.0 (2026-11-26)

First version: the shared core and the first skill.

- `core/bizdev_core`: exact decimal arithmetic, the venture file, the interview engine, findings with Hebrew and English text, and a check of whether a number was stated by the founder.
- `pricing-pincer`: the pricing skill on the Pincer method.
  - Cost picture and floor, for software, services and hardware (sale, lease, service).
  - Customer value and ceiling, on all value and on proven value.
  - Corridor, with a stop and a return to diagnosis when it is negative.
  - For each price the founder weighs: what stays with the customer and with the venture. No price is proposed.
  - Three roles through files: cost and value blind to each other, evidence sees both. A gate checks every hand-off.
  - Pilot check: cash, runway and the three conditions for a free or symbolic pilot.
  - Two documents: the founder's report and the customer's value equation.
- Build, guide coverage and mutation tools, and a test suite.

Fixed before the version was used: the entry script compared its own folder with Python's search path without resolving links, so a file planted beside the script could shadow the standard library when the skill was reached through a link. On macOS every temporary folder is such a path. CI on macOS caught it.
