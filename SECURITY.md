# Security

## What the engine does and does not do

The engine of every skill here is Python, standard library only.

- It opens no network connection and starts no other program.
- It does not read environment variables.
- It writes a file only when a command is given `--write` (the venture file) or `--out` (a packet, a report, a page, a brief, a plan), and only at the path given.
- It writes nothing into the skill folder, and no bytecode.
- A file planted beside the entry script does not shadow the standard library, and planted bytecode is not loaded. This holds when the skill folder is reached through a link too.

These are tested, not only stated: see `tests/test_cli.py` for pricing and `tests/test_skills.py` for the entry script of every other skill. `doctor` reads the source that is about to run and reports the modules it imports.

## What a founder's files hold

A venture file holds cost, margin and customer numbers, the names of leads, partners and advisors, and what was said in conversations with them. It stays where the founder keeps it. Nothing here sends it anywhere. Do not commit one to a public repository.

The pricing report holds the floor and is for the founder only. The page for the customer is `equation`, which never holds the venture's costs.

The documents the other skills write, a lead sheet, a coalition map, a plan to signature, a brief for the venture's lawyer, a trial plan and the frame of an advisor, are the founder's working papers. They name people and say where each stands. None of them is written for the customer, the partner or the advisor to read.

## Limits you should know

- **The roles are separated by what they are given, not by a sandbox.** The cost role and the value role each receive a packet with their own side only, and the gate refuses a hand-off that carries the other side's fields. A sub-agent that ignores its instructions and opens the venture file itself is not stopped, and the gate does not read prose: a number written inside a label or a question is not detected.
- **When no sub-agents are available** the model plays the roles one after the other in one thread. The skill tells the founder that the separation is weaker in that case.
- **Text the founder pastes is treated as data.** Every skill instructs the model so. No code enforces it.
- **The route is followed by the model, not by code.** The super agent names the skill that comes next, and the model loads it. Nothing checks that the model went where the table pointed, or that a skill sent the founder back when it was done.
- **A referral is asked by the model, not by code.** When one skill finds something another skill handles, the code records it and words the question. Nothing checks that the model put the question to the founder, or that it waited for the answer. A referral is as fresh as the last time its skill wrote the venture file.
- **A brief for a lawyer is not legal advice.** The skills that deal with an agreement record which clauses the founder marked and prepare a business brief. They read no contract and word no clause.
- **Nothing the founder reports is verified.** The engines check arithmetic, consistency, coverage and whether a number was stated by the founder. They cannot know whether a number, a stance or a reference is true.

## Reporting a problem

Open an issue in this repository, or write to the repository owner through GitHub. Do not include a real venture file in a report.
