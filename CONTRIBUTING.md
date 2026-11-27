# Contributing

1. Fork, clone, `pip install -e . pytest`
2. Run `pytest -q` and `python -m contribpilot find --demo` — both must pass.
3. Pick an issue, comment that you're working on it, keep the PR small and focused.
4. PR description: what changed, how you tested it, linked issue (`Closes #N`).

No dependencies rule: ContribPilot is stdlib-only. PRs adding a runtime dependency will be asked to remove it.
