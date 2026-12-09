<h1 align="center">ContribPilot</h1>

<p align="center"><b>Find open-source issues you can actually get merged — ranked by merge probability, not stars.</b></p>

<p align="center">
  <a href="https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml"><img src="https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/tests-180%20passing-brightgreen" alt="180 tests passing">
  <img src="https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-blue" alt="Zero dependencies">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="MIT License">
</p>

Most "good first issue" finders rank by repo stars. That sends you into mega-repos where 10 people are already fighting over the same issue and maintainers take weeks to reply. ContribPilot scores every issue by **can you actually land this PR?**

| Signal | Points | Why it matters |
|---|---|---|
| Unassigned | +20 | No one is already working on it |
| Beginner label (`good first issue` etc.) | +20 | The repo explicitly welcomes newcomers |
| ≤3 comments | +15 | Low competition, not a battleground |
| Active in last 7 days | +15 | Maintainer is around to review you |
| Fresh but settled (2–60 days old) | +10 | Old enough to be real, young enough to be open |
| Repo 100–10k stars | +10 | Big enough to matter, small enough to get noticed |
| Detailed description (≥200 chars) | +10 | Enough spec to actually start |

## By the Numbers

| Metric | Value |
|---|---|
| Automated tests | **180 passing** |
| Runtime dependencies | **0** — Python standard library only |
| CLI tools | 10+ (find, claim, prep, repo-vet, pr-check, triage, streak, changelog, badges, awesome-entry, license-add) |
| Python | 3.10+ |
| Automation | Daily-digest GitHub Action |

## Quickstart

```bash
python -m contribpilot find --demo                                   # offline demo
python -m contribpilot find --language python --limit 20 --format markdown
python -m contribpilot claim https://github.com/owner/repo/issues/123 --note "working this weekend"
python -m contribpilot claims                                        # your claim tracker
python -m pytest tests/ -q                                           # 180 tests
```

No install step, no dependencies — clone and run with any Python 3.10+.

## The Toolkit

| Command | What it does |
|---|---|
| `find` | Search good-first-issues and rank them by merge probability |
| `claim` / `claims` | Claim an issue and track your claims |
| `prep <issue-url>` | Fork/branch/CONTRIBUTING checklist for a chosen issue |
| `repo-vet <owner/repo>` | Contributor-friendliness score (CONTRIBUTING, code of conduct, templates, activity); `--fixture` for offline use |
| `pr-check` | Validate a PR draft: `Closes #N` link, how-tested section, title ≤ 72 chars, sane body length, no WIP/TODO placeholders; exit 1 on failure |
| `triage <owner/repo#N>` | Summarise an issue (labels, age, comments, assignees) with a one-line "worth claiming?" verdict; `--json` supported |
| `streak` | Claim/contribution streaks and totals from the tracker (current + longest consecutive-day streak); `--json` supported |
| `changelog [path]` | Changelog from a local git log, grouped Features / Bug fixes / Documentation / Other by conventional-commit prefix; breaking changes get their own first section |
| `badges <owner/repo>` | Paste-ready README badge markdown for CI, license, and Python version; `--fixture` for offline use |
| `awesome-entry <owner/repo>` | Ready-to-paste awesome-list entry line, checked against awesome house rules (single line, ≤120 chars, ends with a period…) |
| `license-add <mit\|apache-2.0>` | Full license text with holder/year filled (verbatim canonical texts, offline); refuses to overwrite unless `--force` |

## How the Score Works

Every candidate issue is filtered, then scored out of 100 on the merge-probability signals in the table above — assignment status, beginner labels, comment competition, recent activity, issue age, repo size band, and description quality, with the reasons for every point shown. The finder ranks by that score, not by stars, so the top of your list is the issue most likely to become your merged PR.

## Automation

A **daily-digest GitHub Action** runs the finder on a schedule and commits a dated digest (`daily/<date>.md`) with the day's top pick — so the shortlist is fresh every morning without running anything by hand.

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+, **standard library only** |
| Data | GitHub API |
| Tests | pytest (180) |
| CI / automation | GitHub Actions (CI + daily digest) |

## Project Structure

```
contribpilot/
  cli.py           Command-line entry point
  scoring.py       Merge-probability scoring
  filters.py       Candidate filters
  github_client.py GitHub API client (stdlib)
  tracker.py       Claim tracker + streaks
  prep.py / repo_vet.py / pr_check.py / triage.py
  changelog.py / badges.py / awesome_entry.py / license_add.py
daily/             Daily-digest outputs
tests/             pytest suite (180 tests)
```

## Status

Working and in daily use: 180/180 tests passing, CI green, daily digest running. See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute.

## License

MIT — see [LICENSE](LICENSE).
