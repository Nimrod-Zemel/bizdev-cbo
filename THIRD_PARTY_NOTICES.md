# Third-party notices

BizDev CBO is licensed under Apache-2.0. This file records material of other projects that was adapted in this repository, and nothing else. Ideas and patterns learned from reading other projects are in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

No third-party code is distributed in this repository. The engines use the Python standard library only, and no code here was copied or adapted from another project's source.

`tests/test_repo.py` checks this file against the tree. A file that carries a `THIRD-PARTY:` line must be listed here. A file listed here must exist and carry that line. The license text of every source is in [`licenses/`](licenses), unmodified.

## founder-skills, Copyright 2026 lool ventures, Apache License 2.0

- Source: https://github.com/lool-ventures/founder-skills
- Commit: `9861bb5fcd7349805d787d298435053375e0288b` (v0.28.0)
- License text: `licenses/Apache-2.0-lool-ventures.txt`
- Marker: `THIRD-PARTY: founder-skills`

Derived, modified:

- `README.md`: the page structure of founder-skills' `README.md` (a header image and a badge row, one block per part under the same four labels, getting started, what to expect on a first run, contact), and its `<picture>` pattern for light and dark illustrations. The text and the illustrations are this project's.
- `README.he.md`: the same structure, in Hebrew.

The adaptation was first made in american-business-playbook, by the same author, and reached this repository from there and from grants-inkind-support-IL.

## Used, not distributed

Nothing in this section is copied into the repository or into the plugin.

- **GitHub Actions**: `actions/checkout` and `actions/setup-python` (MIT), referenced by commit in `.github/workflows/`.
- **Inter**, the typeface of the README pictures (SIL Open Font License 1.1), and **librsvg**, which renders them. Both are installed on the machine that draws the pictures. Neither is in the repository.
