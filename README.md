# ContribPilot

**Find open-source issues you can actually get merged — ranked by merge probability, not stars.**

[![CI](https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)

Most "good first issue" finders rank by repo stars. That sends you into mega-repos where 10 people are already fighting over the same issue and maintainers take weeks to reply.

ContribPilot scores every issue by **can you actually land this PR?**

| Signal | Why it matters |
|---|---|
| Unassigned | No one is already working on it |
| ≤3 comments | Low competition, not a battleground |
| Active in last 7 days | Maintainer is around to review you |
| Repo 100–10k stars | Big enough to matter, small enough to get noticed |
| Detailed description | You can start without 5 clarification rounds |
| Beginner label | Maintainer *wants* a first-timer here |

## Quick start (30 seconds, no token needed for demo)

```bash
pip install contribpilot   # or: pip install git+https://github.com/shivbu22/contribpilot
python -m contribpilot find --demo
```

Real search:

```bash
export GITHUB_TOKEN=your_token   # optional, raises rate limits
python -m contribpilot find --language python --limit 20 --format markdown
python -m contribpilot claim https://github.com/owner/repo/issues/123 --note "working this weekend"
python -m contribpilot claims
```

Sample output:

```
[100] Fix typo in quickstart example
      https://github.com/example/awesome-tool/issues/12  (example/awesome-tool)
```

## Daily automation

This repo ships a GitHub Action (`.github/workflows/daily-digest.yml`) that runs every morning, finds fresh issues for your languages, and opens/updates a **Daily Digest** issue in your own repo. Fork it, set your languages in the workflow, done — a fresh, ranked shortlist every day without opening 40 tabs.

## Why not the other finders?

They list issues. ContribPilot ranks by merge probability, explains *why* each issue scored what it did, tracks your claims so you never double-claim, and automates the daily hunt. Zero dependencies — pure Python stdlib.

## Roadmap

- [x] Merge-probability scoring + explanations
- [x] Daily digest GitHub Action
- [x] Claim tracker
- [ ] Maintainer-response-time signal (needs repo-level API enrichment)
- [ ] Competing-PR detection
- [x] `contribpilot prep <issue-url>` — fork/branch/CONTRIBUTING checklist for a chosen issue
- [x] `contribpilot repo-vet <owner/repo>` — contributor-friendliness score (CONTRIBUTING, code of conduct, templates, activity); `--fixture` for offline use
- [x] `contribpilot pr-check --title ... --body ...` — validate a PR draft: Closes #N link, how-tested section, title ≤ 72 chars, sane body length, no WIP/TODO placeholders; exit 1 on failure
- [x] `contribpilot changelog [path] [--since DATE] [--until DATE] [--output FILE]` — changelog from a local git log, grouped Features / Bug fixes / Documentation / Other by conventional-commit prefix
- [x] `contribpilot badges <owner/repo> [--workflow FILE]` — README badge markdown for CI (first active workflow, preferring ci/test), license, and Python version from `requires-python`; `--fixture` for offline use
- [x] `contribpilot license-add <mit|apache-2.0> --holder NAME [--year YYYY] [--output FILE]` — full MIT or Apache-2.0 license text with holder/year filled (verbatim canonical texts, offline); refuses to overwrite an existing file unless `--force`
- [x] `contribpilot triage <owner/repo#N|issue-url> [--file export.json]` — summarise an issue JSON export (labels, age, comments, assignees) and give a one-line "worth claiming?" verdict from the scoring rules; `--json` for machine-readable output
- [x] `contribpilot streak [--file FILE]` — claim/contribution streak and totals from the claim tracker (current + longest consecutive-day streak, totals by status); new claims are date-stamped automatically; `--json` for machine-readable output
- [x] `contribpilot awesome-entry <owner/repo> [--description TEXT] [--name NAME] [--category CAT]` — ready-to-paste awesome-list entry line (`- [Name](url) - Description.`) built from live repo data, checked against awesome house rules (single line, no leading A/An, ends with a period, ≤120 chars, no "awesome", doesn't repeat the name); auto-fixes the trailing period, `--fixture` for offline use

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Issues labelled `good first issue` in this repo are genuinely scoped for first-timers.

## License

MIT — see [LICENSE](LICENSE).

---
If ContribPilot saved you time hunting for an issue, a star helps other beginners find it.
