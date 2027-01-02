<h1 align="center">ContribPilot</h1>

<p align="center"><b>Find open-source issues you can actually get merged — ranked by merge probability, not stars.</b></p>

<p align="center">
  <a href="https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml"><img src="https://github.com/shivbu22/contribpilot/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/tests-277%20passing-brightgreen" alt="277 tests passing">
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
| Competing open PRs (`linked_prs`) | −10 / −20 | Someone may already be fixing it — detected via `find_competing_prs` |
| Maintainer response (`maintainer_response_hours`) | +5 / +3 / −5 / −10 | Median first-response ≤1d / ≤3d helps; >1wk / >2wk hurts — `median_response_hours` computes it from created/first-reply pairs |

## By the Numbers

| Metric | Value |
|---|---|
| Automated tests | **277 passing** |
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
python -m pytest tests/ -q                                           # 277 tests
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
| Tests | pytest (277) |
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
tests/             pytest suite (277 tests)
```

## Status

Working and in daily use: 277 tests passing, CI green, daily digest running. See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute.

## Roadmap

- [x] Merge-probability scoring + explanations
- [x] Daily digest GitHub Action
- [x] Claim tracker
- [x] Maintainer-response-time signal — `contribpilot.scoring.median_response_hours` takes the median of (created, first maintainer reply) pairs; set `Issue.maintainer_response_hours` (or `maintainer_response_hours` / `maintainer_response_samples` in a triage export) and scoring adds +5 (≤1d) / +3 (≤3d) or −5 (>1wk) / −10 (>2wk), unknown has no effect
- [x] Competing-PR detection — `contribpilot.scoring.find_competing_prs` flags open PRs that reference the issue number or share significant title words; set `Issue.linked_prs` (or `linked_prs` in a triage export) and scoring applies a −10/−20 penalty with the reason shown
- [x] `contribpilot prep <issue-url>` — fork/branch/CONTRIBUTING checklist for a chosen issue
- [x] `contribpilot repo-vet <owner/repo>` — contributor-friendliness score (CONTRIBUTING, code of conduct, templates, activity); `--fixture` for offline use
- [x] `contribpilot pr-check --title ... --body ...` — validate a PR draft: Closes #N link, how-tested section, title ≤ 72 chars, sane body length, no WIP/TODO placeholders; exit 1 on failure
- [x] `contribpilot changelog [path] [--since DATE] [--until DATE] [--output FILE]` — changelog from a local git log, grouped Features / Bug fixes / Documentation / Other by conventional-commit prefix; breaking changes (`feat!:` etc.) get their own first section
- [x] `contribpilot badges <owner/repo> [--workflow FILE]` — README badge markdown for CI (first active workflow, preferring ci/test), license, and Python version from `requires-python`; `--fixture` for offline use
- [x] `contribpilot license-add <mit|apache-2.0> --holder NAME [--year YYYY] [--output FILE]` — full MIT or Apache-2.0 license text with holder/year filled (verbatim canonical texts, offline); refuses to overwrite an existing file unless `--force`
- [x] `contribpilot triage <owner/repo#N|issue-url> [--file export.json]` — summarise an issue JSON export (labels, age, comments, assignees) and give a one-line "worth claiming?" verdict from the scoring rules; `--json` for machine-readable output
- [x] `contribpilot streak [--file FILE]` — claim/contribution streak and totals from the claim tracker (current + longest consecutive-day streak, totals by status); new claims are date-stamped automatically; `--json` for machine-readable output
- [x] `contribpilot awesome-entry <owner/repo> [--description TEXT] [--name NAME] [--category CAT]` — ready-to-paste awesome-list entry line (`- [Name](url) - Description.`) built from live repo data, checked against awesome house rules (single line, no leading A/An, ends with a period, ≤120 chars, no "awesome", doesn't repeat the name); auto-fixes the trailing period, `--fixture` for offline use
- [x] Daily digest fallback search pools — when the primary pool (good first issue, low discussion) has no fresh issues left, the digest widens to any discussion, then to "help wanted", and notes which pool produced the day's list (`contribpilot.github_client.search_with_fallbacks`)
- [x] Non-code-task filter — `contribpilot.filters.is_noncode` drops issues that are not claimable code/docs work (physical hardware-test calls, surveys, meetups, hiring posts) from the digest pool, so a hardware-testing issue can no longer top the list

- [x] Issue-search query fix — removed the `stars:` qualifier from issue search (it is a repository-search qualifier; in issue search it collapsed 72,120 matches to 15 and starved the digest pools for over a week); pools now key on label + low discussion (`comments:<=3`), with a regression test banning `stars` from pool queries
- [x] Digest search pagination — when page 1 of every pool is already in the digest index, `search_with_fallbacks` digs to pages 2-3 (best pool first) instead of reporting a dry day; short pages mark a pool exhausted so no wasted queries

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Issues labelled `good first issue` in this repo are genuinely scoped for first-timers.

## License

MIT — see [LICENSE](LICENSE).
- [x] Digest per-repo cap — at most 2 issues from any one repo in the daily top 10 (`contribpilot.scoring.select_diverse`), so one repo filing a batch of beginner issues cannot flood the list; backfills in rank order on quiet days, top pick unchanged
- [x] Deterministic rank tie-breaking — equal scores (the norm: eight issues tied at 90 on 2026-12-14) now order by fewer comments, then most recently updated, then URL (`contribpilot.scoring.rank`), instead of search-API return order deciding the Project of the Day
- [x] Probe/eval issue filter — `contribpilot.filters.is_noncode` also drops eval/red-team probe issues filed against agent repos (`probe: ...`, `[probe] ...`, red-team/jailbreak/prompt-injection probe|test|eval titles), which test model behaviour and offer no claimable PR; anchored patterns keep code work like "Add liveness probe endpoint" and "Fix prompt injection in the parser"
- [x] Scenario-fixture filter — `contribpilot.filters.is_noncode` also drops eval-scenario fixture issues (a `Scenario: ...` title plus at least two fixture-authoring markers in the body: `must_not`, "scenario idea", "next free id", `status: draft`, category backticks), which topped the 2026-12-17 digest at #1; a plain bug report titled "Scenario: ..." still passes
- [x] Claim-in-comments detection — `contribpilot.scoring.find_claim_comments` flags comments claiming an issue ("I'd like to work on this", "please assign this to me", `/assign`) while it stays unassigned, ignoring questions and withdrawals; set `Issue.claim_comments` (or `claim_comments` / `comment_bodies` in a triage export) and scoring applies a −15/−25 penalty with the reason shown
- [x] Welcome/announcement meta-issue filter — `contribpilot.filters.is_noncode` also drops welcome posts and restart announcements ("Welcome! Contribute to X (good first issues inside)", "Project X Is Restarting — ... Looking for Builders") that scored 90/80 in the 2026-12-20 digest; anchored patterns keep code work like "Fix welcome page redirect" and "Add a 'looking for contributors' section to the README"
- [x] Markdown escaping for digest tables — `contribpilot.markdown.issue_link` escapes `[`, `]`, `|` and backslashes in issue titles (and collapses newlines) so a title like `[feature] Add ...` no longer renders as a nested-bracket link or splits the table; wired into the CLI markdown format and both digest scripts
- [x] Live claim-comment enrichment — the digest and `find` now fetch comment bodies for the preliminary top 15 issues (`contribpilot.github_client.enrich_claim_comments`, fail-soft per issue, capped) and set `Issue.claim_comments` before final ranking, so an unassigned-but-claimed issue takes the −15/−25 penalty live instead of only in offline triage exports (2026-12-22: aw3-technology/openeye.sh#71 topped the digest at 90 while its only comment that morning was "I'd like to take this on...")
- [x] Claim-comment phrasing coverage — `find_claim_comments` now also catches "Let me take this", "Assign to me", "Working on this now!", "I will pick this up" and "Happy to take this on", and its withdrawal check no longer suppresses real claims that merely contain a negation elsewhere ("Not sure yet, but I'll work on this"); real withdrawals ("stopped working", "dropping this", "unassign") still do not count
- [x] Digest per-owner cap — at most 3 issues from any one owner in the daily top 10 (`contribpilot.scoring.select_diverse`, `per_owner=3`, `None` disables), so an owner filing beginner issues across many repos cannot flood the list the way neul-labs took 5 of 10 slots across four repos on 2026-12-24; backfills in rank order on quiet days, top pick unchanged
- [x] Locked-issue filter — a maintainer-locked issue accepts no new comments, so it cannot be claimed in-thread; `Issue.locked` is now populated from the search API and triage exports, `filter_issues` drops locked issues from the digest pool, and triage returns a "No" verdict with the reason instead of scoring it as claimable
- [x] Blocking-label filter — an issue can carry both `good first issue` and `blocked` (the beginner label is rarely removed when the blocker lands); `contribpilot.filters.blocking_labels` recognises blocked / on-hold / wontfix / duplicate / invalid / do-not-work labels (including `status: blocked` and `blocked by upstream` forms, but not `unblocked` or `needs discussion`), `filter_issues` drops them from the digest pool, and triage returns a "No" verdict naming the label
- [x] Beginner-label normalisation — `contribpilot.scoring.beginner_labels` recognises the ways repos actually spell the welcome (`help-wanted`, `beginner-friendly`, `first-timers-only`, `up_for_grabs`, `difficulty: easy`, `good first issue 🌱`, `type: good first issue`) instead of exact-matching five strings, so those issues earn the +20 beginner-label bonus; lookalikes (`difficulty: hard`, `not beginner friendly`) still do not, and triage's weakest-factor check now shares the same function instead of its own drifting copy of the label set
- [x] Closed-issue filter — `Issue.state` is now populated from the search API and triage exports; `filter_issues` drops closed issues from the digest pool and triage returns a "No" verdict for them, instead of a resolved/declined issue scoring exactly like an open one (search asks `is:open`, but a triage export or a re-checked stale entry can be closed)
- [x] Translation-language penalty — `contribpilot.scoring.translation_language` detects a translation issue's target language from its title ("Translate the installation guide into Portuguese", which topped the 2026-12-29 digest at 90); scoring applies −20 when that language is not in `known_languages` (default English/Hindi, `None` disables), so a docs task needing fluency the contributor does not have no longer outranks claimable code work; code titles like "Fix translation cache key" never match
- [x] Poll / quick-vote filter — `contribpilot.filters.is_noncode` also drops poll issues ("Poll: ...", `[poll] ...`) and quick-vote bodies (at least two of: quick vote, vote on this post, react to this post, cast your vote, no code needed), which topped the 2026-12-30 digest at 90 with a reaction vote needing no code; a single marker still passes, so "no code needed, just update the README" docs tasks and poll-feature code work stay claimable
- [x] Required-language penalty — `contribpilot.scoring.required_language` extends the translation check to language-content work that never says "translate" ("Add Chinese prompt-injection heuristics, README_ZH.md...", which scored 80 in the 2026-12-31 digest; also "Add support for Korean", localised `README_<code>.md` files); scoring applies −20 when that language is not in `known_languages`, while code work like "Fix Chinese character encoding" or "Add Japanese date formatting" still passes unpenalised
- [x] Contribution-farming filter — `contribpilot.filters.is_noncode` also drops open-ended farming tasks with no scoped target ("Add a one-line docstring to any Python solution (5 min)", which scored 80 in the 2027-01-01 digest; "Add your name to the contributors list"), where dozens of identical PRs compete; anchored patterns keep scoped work like "Add docstring to the Parser class" and "Add retry handling to any failed request"
- [x] Domain-expert penalty — `contribpilot.scoring.domain_expert_requirement` detects issues explicitly needing a domain expert ("a person who knows bioinformatics pipelines has read them", which topped the 2027-01-02 digest at 90; "domain expert in tax law", "expertise in X is required", "needs a kubernetes expert"); scoring applies −20 unless the domain is in `known_domains` (`None` disables), while code work like "Fix expert-system rule parser" still passes unpenalised
