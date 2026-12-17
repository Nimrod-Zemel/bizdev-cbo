# Roadmap

What is built, and what is planned in the order it is planned.

## Built

The order follows the specification, section "תוכנית בנייה".

1. **The shared core and pricing-pincer.** Version 0.1.0. Everything after it is version 0.2.0.
2. **The core, extended.** Leads and deals, a conversation log, and a log of actions and effort that every skill writes to. Rules as data, and the command line every later skill runs on.
3. **Sales call and proof of value.** Lead research, BANT by customer type, the call structure, and the signs for a fast no, shown as questions and never as rules. Running the proof of value, the check of its agreement by tier, and a brief for the venture's lawyer. Guidance and flags only, no legal drafting.
4. **Direct sales, and ICP and market friction.** The stages of the direct process, its checks, the effort log and the list of what to do and what to avoid. The ICP as a living document, the signs a customer gives, and the channels to the first conversations, offset included, pointing to the offset guide of grants-inkind-support-il. Both are built from the author's own material.
5. **Coalition selling, indirect go-to-market, funnel and pipeline, and the Advisory Board.** The coalition map of seven figures, the colour of a deal by the guide's traffic light, the objections and the plan to signature. The readiness gate before a distributor, the scorecard of a partner, the twenty agreement clauses by tier, a trial period and the running channel. The funnel in counts, the reasons leads stop, the channel behind every deal and the cost of winning a customer. The kind of advisor a need leads to, and the frame of the engagement.
6. **The super agent, bizdev-cbo.** Two questions, the kind of customer and the stage of the venture, and a table that turns the answers into a route through the nine skills, with the stage between the first customers and growth. Three side routes at any stage, the first chapter of the sales guide line by line, and what the venture file already holds.
7. **Referrals, and the way back to the super agent.** Version 0.3.0, and what the first sessions with a model showed in version 0.4.1. A skill records in the venture file a finding that another skill handles, and one table in the super agent turns it into a question for the founder. Every one of the nine skills ends by sending the founder back to the super agent.
8. **A guest skill, the twin of a repository of its own.** Version 0.4.0. Traffic-Light Pilot Agreements is carried here whole, the same folder as in its own repository, and a lock notices a change that was made in one place only. The super agent does not route to it.

Every skill reads and writes the same venture file, so a number is defined once.

## Next

Additions from outside sources are not in any skill. Each waits for the author's approval, row by row, in the specification.

1. **The author's rulings on what was built by default.** Where a guide or a ruling left room, the build chose a default. Every default is listed in `docs/ASSUMPTIONS.he.md`, and in each skill's `references/method.md`.
2. **Real cases.** Three to five anonymized cases from the author, as tests of the engines.
3. **A run with a model.** Four short sessions were run on 17 December 2026, not through the installed plugin: `docs/LIVE_RUN.md`. Still ahead: the scenarios in `evals/`, written for every skill and not run, one session from the super agent through a full route, and the three pricing roles as sub-agents.

## pricing-pincer

- Keep, in the venture file, which computed numbers the founder has confirmed. Today the gate asks once, at intake.
- Segments: a corridor per segment, and tiers derived from it.
- Repricing existing customers.
- More than one customer in one file.
- Run the scenarios in `evals/` with a model and record the results.
- A real session end to end: install, interview, three sub-agents, gate.

## Repository

- An entry in the marketplace for every skill, so that one skill installs on its own. Today the marketplace installs the whole plugin, and a single skill is taken by copying its folder.
- A release file, so that the plugin installs in the Claude apps without a clone.
- An icon, for a submission to a plugin directory.
- Windows in CI.
