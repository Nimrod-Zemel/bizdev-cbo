# Guides

The guides a skill is built from, kept as the author wrote them.

**These files are not open source.** Copyright Nimrod Zemel and Dan Launchpad. All rights reserved. The Apache-2.0 licence of this repository covers the code and does not cover anything in this folder.

The owner states that all consents to publish these guides are in place and that he owns their content (28 November 2026).

## What is in a guide folder

| File | What it is |
| --- | --- |
| `*.docx` | The author's file, as received. This is the source |
| `*.md` | A reading copy generated from the source by `tools/guide.py --convert`. Never edited by hand |
| `coverage.json` | For every section of the guide: where the skill holds it, or why it does not |

`python3 tools/guide.py --check` verifies that the reading copy matches the source, that every section is accounted for, and that lists the skill quotes are verbatim.

## pricing-pincer

`pricing-pincer-guide.he.docx` is version V2 of the guide with two edits of 26 November 2026: the opening paragraph of section 5 (no rule of thumb for the share of value to capture), and the removal of the reference to a spreadsheet from appendix C. The version line inside the document still reads V2, 05/08/2026.
