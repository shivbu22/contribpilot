# First 5 issues to open in this repo at launch
Visitors who can contribute immediately are far more likely to star/fork. Open these as real GitHub issues with label `good first issue`:

1. **Add a spam/bounty-repo filter** — live results surface bounty-farming repos (e.g. token-bounty issues). Add a denylist + heuristic (title contains "bounty" + token names) and a `--no-bounty` flag default ON. Scoped: scoring.py + cli flag + 1 test.
2. **Enrich repo stars via repo API** — search API returns 0 stars today; fetch repo endpoint for top 20 results only, cache it. Scoped: github_client.py + test with fixture.
3. **`contribpilot prep <issue-url>`** — print fork/branch-name/CONTRIBUTING checklist for a chosen issue. Scoped: new cli subcommand, no network in v1.
4. **Add TypeScript / Go language presets** — docs + examples only.
5. **Demo GIF / screenshot for README** — record `find --demo` terminal output, add above the fold.

Also open: Daily Digest issue will be auto-created by the Action on first run.
