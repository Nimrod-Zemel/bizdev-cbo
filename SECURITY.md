# Security

## What the engine does and does not do

The engine of every skill here is Python, standard library only.

- It opens no network connection and starts no other program.
- It does not read environment variables.
- It writes a file only when a command is given `--write` (the venture file) or `--out` (a packet, a report, a page), and only at the path given.
- It writes nothing into the skill folder, and no bytecode.
- A file planted beside the entry script does not shadow the standard library, and planted bytecode is not loaded. This holds when the skill folder is reached through a link too.

These are tested, not only stated: see `tests/test_cli.py`. `doctor` reads the source that is about to run and reports the modules it imports.

## What a founder's files hold

A venture file holds cost, margin and customer numbers. It stays where the founder keeps it. Nothing here sends it anywhere. Do not commit one to a public repository.

The report holds the floor and is for the founder only. The page for the customer is `equation`, which never holds the venture's costs.

## Limits you should know

- **The roles are separated by what they are given, not by a sandbox.** The cost role and the value role each receive a packet with their own side only, and the gate refuses a hand-off that carries the other side's fields. A sub-agent that ignores its instructions and opens the venture file itself is not stopped, and the gate does not read prose: a number written inside a label or a question is not detected.
- **When no sub-agents are available** the model plays the roles one after the other in one thread. The skill tells the founder that the separation is weaker in that case.
- **Text the founder pastes is treated as data.** The skill instructs the model so. No code enforces it.
- **The numbers are not verified.** The engine checks arithmetic, consistency and whether a number was stated by the founder. It cannot know whether a number is true.

## Reporting a problem

Open an issue in this repository, or write to the repository owner through GitHub. Do not include a real venture file in a report.
