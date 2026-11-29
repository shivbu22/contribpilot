"""Prep pack generator: turn an issue URL into everything you need to start.

Usage: python -m contribpilot prep https://github.com/owner/repo/issues/123 [--title "..."]
Outputs a markdown pack: fork/clone commands, branch name, claim comment,
and a PR checklist. Pure functions, no network.
"""
from __future__ import annotations
import re

ISSUE_RE = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/issues/(\d+)$")

def parse_issue_url(url: str) -> tuple[str, str, int]:
    m = ISSUE_RE.match(url.strip())
    if not m:
        raise ValueError(f"Not a GitHub issue URL: {url}")
    return m.group(1), m.group(2), int(m.group(3))

def branch_name(title: str, number: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "issue").lower()).strip("-")[:40].strip("-")
    return f"fix/{number}-{slug}" if slug else f"fix/{number}"

def prep_pack(url: str, title: str = "") -> str:
    owner, repo, number = parse_issue_url(url)
    branch = branch_name(title, number)
    display = title or f"issue #{number}"
    return f"""# Prep pack — {owner}/{repo} #{number}: {display}

Issue: {url}

## Start commands
```bash
# fork on GitHub first (repo page > Fork), then:
git clone https://github.com/<your-username>/{repo}.git
cd {repo}
git remote add upstream https://github.com/{owner}/{repo}.git
git checkout -b {branch}
```

## Claim comment (post on the issue before starting)
> Hi, I'd like to work on this. I'll open a draft PR shortly — please let me know if someone else is already on it.

## While working
- [ ] Read CONTRIBUTING.md and the code of conduct
- [ ] Locate the exact file(s) before editing; reproduce first if it's a bug
- [ ] Smallest change that resolves the issue; add/update a test if the repo has tests
- [ ] Run the repo's own checks locally

## PR description (copy, then fill)
```
## What
<one or two sentences>

## How tested
<commands run and results>

Closes #{number}
```

## After opening
- [ ] Reply to review comments within 24h
- [ ] Keep the branch rebased on upstream main if review takes days
"""
