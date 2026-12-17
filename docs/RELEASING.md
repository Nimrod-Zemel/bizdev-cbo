# Releasing

## Every change

```
python3 tools/build.py
python3 tools/guide.py --check
python3 -B -m unittest discover -s tests -t tests
claude plugin validate . && claude plugin validate ./bizdev-cbo
```

`python3 tools/mutate.py` runs the mutation tests: it changes every engine and the shared core in one small way at a time and expects a test to notice. It takes several minutes, and CI runs it once on every push. A change that truly makes no difference is recorded in `tools/mutants_accepted.json` with its reason.

## A new version

The version is written in these places, and tests check that they agree:

- `bizdev-cbo/.claude-plugin/plugin.json`
- `.claude-plugin/marketplace.json`
- the `__init__.py` of every engine, under `bizdev-cbo/skills/<name>/scripts/<package>/`
- the first entry of `CHANGELOG.md`
- the version line near the top of `README.md` and of `README.he.md`

The first entry of `CHANGELOG.md` also holds the lists of what was checked for the version and what was not. The README points to it, and a test reads it.

## A twin

A skill listed in `TWINS` in `tools/build.py` also has a repository of its own, and its folder here is the same folder. Change it in both places, compare the two with `python3 tools/twin.py --against <name> <path to the other copy>`, and then run `python3 tools/twin.py --lock`. A change that is made here only fails the tests.

## The pictures

`python3 tools/make_assets.py` writes the SVG sources of the README pictures to `assets/src/` and renders them to PNG in `assets/`. Rendering needs `rsvg-convert` and the Inter typeface on the machine. Neither is needed for anything else. A test compares the SVG sources with what the tool draws, so run the tool after any change to a drawing, and look at the pictures before the commit.

## Commits

- The author and the committer of every commit is the repository owner, with the GitHub noreply address.
- A commit message carries no co-author line for an assistant and no link to a session.
- A commit that copies or adapts someone else's code links to its source, and the file is listed in `THIRD_PARTY_NOTICES.md`.

Check before the first push of a clone: `git log -1 --format=fuller`. A pushed commit cannot be edited.

## The repository is public

What was required before that, and where each item stands:

1. Consent to publish the method, the question lists and the guide: the owner states that all consents are in place and that he owns the content (28 November 2026).
2. The rights-holder line in `LICENSE` reads "Nimrod Zemel".
3. The lines in `ACKNOWLEDGEMENTS.md` are still to be reviewed by the owner.
4. One full run with a model, from the super agent through a route, and founders who read a report: not done yet. Four short sessions with a model were run on 17 December 2026, and `docs/LIVE_RUN.md` says how and what they do not show.
5. No venture file, hand-off or report of a real venture may enter the history. The example ventures under `tests/` are invented.
