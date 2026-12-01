# Guides

The guides a skill is built from, kept as the author wrote them.

**These files are not open source.** Copyright Nimrod Zemel and Dan Launchpad. All rights reserved. The Apache-2.0 licence of this repository covers the code and does not cover anything in this folder.

The owner states that all consents to publish these guides are in place and that he owns their content (28 November 2026).

## What is in a guide folder

| File | What it is |
| --- | --- |
| `*.docx` | The author's file, as received. Where there is one, it is the source |
| `*.md` | A reading copy. Generated from the `.docx` by `tools/guide.py --convert` where there is one. Otherwise copied from the author's page or PDF, and the first line of the copy says from where and when |
| `coverage.json` | For every section of the guide: where a skill holds it, or why none does |

`python3 tools/guide.py --check` verifies that a reading copy matches its `.docx` where there is one, that every section is accounted for, and that the lists a skill quotes are word for word from the guide. One guide may feed several skills.

A reading copy holds what the author wrote for founders. A closing section addressed to the program lead, where a page has one, is internal and is not copied.

## pricing-pincer

`pricing-pincer-guide.he.docx` is version V2 of the guide with two edits of 26 November 2026: the opening paragraph of section 5 (no rule of thumb for the share of value to capture), and the removal of the reference to a spreadsheet from appendix C. The version line inside the document still reads V2, 05/08/2026.

## sales

`sales-guide.he.md` is the sales guide, V3 of 28 December 2025. It was received as a PDF and the copy was typed from it, so line breaks and lists were rebuilt by hand. It is the governing version of BANT, by customer type, and it feeds the sales-call skill. Its first chapter, the approach by the kind of customer and by the stage of the venture, also feeds the routing skill, bizdev-cbo, which quotes it line by line.

## bant

`bant-guide.en.md` is the English version on the author's BANT page. By the author's decision of 26 November 2026 only its last section, the review after a call, is used. The other sections are listed in `coverage.json` as left out, with the reason.

## pilot-traffic-light

`pilot-traffic-light.he.md` and `pilot-traffic-light.en.md` are the two versions on the author's page, V4 of 11 May 2025. They feed the proof-of-value skill, which quotes the names of the fourteen clauses in both languages.

## coalition-selling

`coalition-selling-guide.he.md` and `coalition-selling-guide.en.md` are the two versions on the author's page, V1 of 18 October 2026. They feed the coalition-selling skill, which quotes the figures, the objection bank, the conditions of the traffic light and the lists in both languages. The sample map of appendix A is a test case of the skill.

## indirect-gtm

`indirect-gtm-guide.he.md` is the author's guide to selling through distributors, agents and channel partners, V1 of 16 November 2026, in Hebrew. It feeds the indirect-gtm skill. The Hebrew texts of the skill are quoted from it, and the English ones are a translation written for the skill.

## advisory-board

`advisory-board-guide.en.md` is the author's guide to building an Advisory Board, V3 of 20 August 2025, in English. It feeds the advisory-board skill. The page names four templates and holds none of them.

## No guide

The funnel-pipeline skill has no guide in this folder. It is built from the Classic Funnel model of Dr. Eyal Benjamin, whose slide is not kept here, and from a page of working notes that is not published. The icp-friction and direct-sales skills have no guide of their own: they rest on the combined knowledge and experience of several managers in the field, and on the guides named in `docs/SOURCES.md`. The routing skill has no guide of its own: it is built from chapter 1 of the sales guide and from the routing table in the specification.
