# Releasing

## Every change

```
python3 tools/build.py
python3 tools/guide.py --check
python3 -B -m unittest discover -s tests -t tests
claude plugin validate . && claude plugin validate ./bizdev-cbo
```

`python3 tools/mutate.py` runs the mutation tests: it changes the arithmetic, the gate and the shared core in one small way at a time and expects a test to notice. It takes a few minutes, and CI runs it once on every push. A change that truly makes no difference is recorded in `tools/mutants_accepted.json` with its reason.

## A new version

The version is written in four places, and a test checks that they agree:

- `bizdev-cbo/.claude-plugin/plugin.json`
- `.claude-plugin/marketplace.json`
- `bizdev-cbo/skills/pricing-pincer/scripts/pincer_engine/__init__.py`
- the first entry of `CHANGELOG.md`

## Commits

- The author and the committer of every commit is the repository owner, with the GitHub noreply address.
- A commit message carries no co-author line for an assistant and no link to a session.
- A commit that copies or adapts someone else's code links to its source, and the file is listed in `THIRD_PARTY_NOTICES.md`.

Check before the first push of a clone: `git log -1 --format=fuller`. A pushed commit cannot be edited.

## Before the repository becomes public

1. Dan Launchpad agrees to publish the method, the question lists and the guide, or the guide folder is removed.
2. The rights-holder line in `LICENSE` is confirmed.
3. The lines in `ACKNOWLEDGEMENTS.md` are reviewed.
4. One full run with a model, and founders who read a report.
5. No venture file, hand-off or report of a real venture is in the history.
