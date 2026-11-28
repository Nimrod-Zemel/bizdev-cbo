# Changelog

## Unreleased

Documentation only, 28 November 2026. No code changed.

- Nine skills. Direct sales is a skill of its own, beside the sales call and coalition selling.
- The owner states that all consents to publish the guides are in place. The repository is public.
- Hebrew documents use one term for the advisory board, the one the owner writes.
- Credit to Dr. Eyal Benjamin for the funnel model.
- The roadmap follows the new build order. No skill waits for content any more.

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
