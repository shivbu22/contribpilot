"""triage: summarise an issue JSON export and give a "worth claiming?" verdict.

Before you claim an issue, you want the facts in one place: what labels it
carries, how old it is, how many people are already talking about it, and
whether anyone is assigned. This module reads either a GitHub issue JSON
export (``gh issue view N --json ...`` or the API's issue payload) or fetches
the issue live, then scores it with the same merge-probability rules as
``scoring.score_issue`` and turns the score into a one-line verdict:

    score >= 65 ......... Yes — worth claiming
    score 40–64 ......... Maybe — check the weakest signal first
    score < 40 .......... Probably not — weak merge-probability signals
    assigned ............ No — someone is already on it (overrides the score)
    stale (>180d quiet) . verdict capped at Maybe — confirm it still matters

Fully testable offline: pass a fixture dict (the issue JSON export) and no
network is touched. The CLI accepts ``--file export.json`` for exactly that::

    contribpilot triage octocat/hello-world#42
    contribpilot triage https://github.com/octocat/hello-world/issues/42
    contribpilot triage octocat/hello-world#42 --file issue.json --json
"""
from __future__ import annotations
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .scoring import Issue, _age_days, score_issue

API = "https://api.github.com"

# Verdict bands on the 0-100 merge-probability score.
YES_AT = 65
MAYBE_AT = 40
# An issue untouched this long may be abandoned or already fixed elsewhere.
STALE_DAYS = 180

_ISSUE_URL_RE = re.compile(
    r"^https?://github\.com/([^/]+)/([^/]+)/issues/(\d+)/?$")
_ISSUE_REF_RE = re.compile(r"^([^/\s]+)/([^/\s#]+)#(\d+)$")


@dataclass
class IssueSummary:
    issue: Issue
    score: int
    reasons: list[str] = field(default_factory=list)
    age_days: float | None = None
    updated_days: float | None = None
    flags: list[str] = field(default_factory=list)
    verdict: str = ""
    verdict_reason: str = ""

    def as_dict(self) -> dict:
        return {"title": self.issue.title, "url": self.issue.url,
                "repo": self.issue.repo,
                "labels": list(self.issue.labels),
                "assignees": self.issue.assignees,
                "comments": self.issue.comments,
                "age_days": self.age_days,
                "updated_days": self.updated_days,
                "score": self.score, "reasons": list(self.reasons),
                "flags": list(self.flags),
                "verdict": self.verdict,
                "verdict_reason": self.verdict_reason}


def _labels(raw) -> list[str]:
    """Labels arrive as [{"name": ...}] from the API or ["..."] in exports."""
    out = []
    for item in raw or []:
        if isinstance(item, dict):
            name = item.get("name")
            if name:
                out.append(str(name))
        elif isinstance(item, str):
            out.append(item)
    return out


def _assignee_count(raw) -> int:
    if isinstance(raw, int):
        return max(0, raw)
    if isinstance(raw, list):
        return len(raw)
    return 0


def _repo_from(data: dict) -> str:
    repo_url = data.get("repository_url") or ""
    if "/repos/" in repo_url:
        return repo_url.rsplit("/repos/", 1)[-1]
    url = data.get("html_url") or data.get("url") or ""
    m = _ISSUE_URL_RE.match(url)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    return data.get("repo") or ""


def issue_from_export(data: dict) -> Issue:
    """Build an Issue from a GitHub issue JSON export (API payload shape).

    Tolerates the shapes ``gh issue view --json`` and the raw API return:
    labels as objects or strings, assignees as a list or a count, and the
    repo taken from ``repository_url`` or the issue URL.
    """
    if not isinstance(data, dict):
        raise ValueError("issue export must be a JSON object")
    title = data.get("title") or ""
    url = data.get("html_url") or data.get("url") or ""
    if not title and not url:
        raise ValueError("issue export has neither a title nor a URL")
    return Issue(
        title=str(title), url=str(url), repo=_repo_from(data),
        labels=_labels(data.get("labels")),
        assignees=_assignee_count(data.get("assignees")),
        comments=int(data.get("comments") or 0),
        created_at=str(data.get("created_at") or ""),
        updated_at=str(data.get("updated_at") or ""),
        repo_stars=int(data.get("repo_stars") or 0),
        body=str(data.get("body") or ""),
    )


def parse_issue_ref(ref: str) -> tuple[str, str, int]:
    """Parse "owner/repo#123" or a full github.com issue URL."""
    ref = (ref or "").strip()
    m = _ISSUE_URL_RE.match(ref)
    if m:
        return m.group(1), m.group(2), int(m.group(3))
    m = _ISSUE_REF_RE.match(ref)
    if m:
        return m.group(1), m.group(2), int(m.group(3))
    raise ValueError(
        "expected owner/repo#123 or https://github.com/owner/repo/issues/123")


def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def fetch_issue(owner: str, repo: str, number: int) -> dict:
    """Fetch one issue from the GitHub API (issue payload shape)."""
    req = urllib.request.Request(
        f"{API}/repos/{owner}/{repo}/issues/{number}",
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "contribpilot/0.1"})
    tok = _token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"issue not found on GitHub: {owner}/{repo}#{number}") from e
        if e.code == 403:
            raise RuntimeError("GitHub rate limit hit (403). Set GITHUB_TOKEN and retry.") from e
        raise


def _weakest_factor(issue: Issue, summary: "IssueSummary") -> str:
    """Name the single biggest reason a Maybe verdict is not a Yes."""
    if issue.comments > 7:
        return f"{issue.comments} comments — high competition"
    labels = {l.lower() for l in issue.labels}
    if not (labels & {"good first issue", "help wanted", "good-first-issue",
                      "beginner friendly", "documentation"}):
        return "no beginner label — maintainer may not want a first-timer"
    if summary.updated_days is not None and summary.updated_days > STALE_DAYS:
        return "stale — no activity for a long time"
    if not issue.body or len(issue.body) < 200:
        return "thin description — scope may need clarifying first"
    if issue.assignees:
        return "already assigned"
    return "mixed signals — read the thread before claiming"


def summarise(issue: Issue, now: datetime | None = None) -> IssueSummary:
    """Score an issue and produce the one-line worth-claiming verdict."""
    now = now or datetime.now(timezone.utc)
    score, reasons = score_issue(issue, now)
    summary = IssueSummary(
        issue=issue, score=score, reasons=reasons,
        age_days=_age_days(issue.created_at, now),
        updated_days=_age_days(issue.updated_at, now),
    )
    if issue.assignees:
        summary.flags.append(
            f"assigned to {issue.assignees} person(s) — someone is already on it")
    if issue.comments > 7:
        summary.flags.append(
            f"{issue.comments} comments — contested thread, expect competition")
    if summary.updated_days is not None and summary.updated_days > STALE_DAYS:
        summary.flags.append(
            f"stale — last activity {summary.updated_days:.0f}d ago, "
            "confirm it still matters before claiming")
    if not issue.body or len(issue.body) < 200:
        summary.flags.append("thin description — scope may need clarifying first")
    if issue.assignees:
        summary.verdict = "No"
        summary.verdict_reason = "already assigned to someone else."
    elif score >= YES_AT:
        summary.verdict = "Yes"
        summary.verdict_reason = "worth claiming — strong merge-probability signals."
    elif score >= MAYBE_AT:
        summary.verdict = "Maybe"
        summary.verdict_reason = f"decent signals, but check this first: {_weakest_factor(issue, summary)}."
    else:
        summary.verdict = "Probably not"
        summary.verdict_reason = (f"weak merge-probability signals "
                                  f"(score {score}/100) — {_weakest_factor(issue, summary)}.")
    # A stale issue never earns an unqualified Yes, however it scores.
    if summary.verdict == "Yes" and any("stale" in f for f in summary.flags):
        summary.verdict = "Maybe"
        summary.verdict_reason = ("stale — no activity for a long time; "
                                  "confirm it still matters before claiming.")
    return summary


def triage_issue(ref: str, data: dict | None = None,
                 now: datetime | None = None) -> IssueSummary:
    """Summarise an issue. ``data`` is a fixture (issue JSON export) for
    offline use; without it, the issue is fetched live from GitHub."""
    if data is None:
        owner, repo, number = parse_issue_ref(ref)
        data = fetch_issue(owner, repo, number)
    return summarise(issue_from_export(data), now=now)


def load_export(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("issue export must be a JSON object")
    return data


def _days_text(days: float | None) -> str:
    if days is None:
        return "unknown"
    if days < 1:
        return "today"
    return f"{days:.0f}d"


def format_report(summary: IssueSummary) -> str:
    issue = summary.issue
    lines = [f"triage: {issue.title}", f"{issue.url}  ({issue.repo or 'unknown repo'})", "",
             f"  labels:    {', '.join(issue.labels) if issue.labels else 'none'}",
             f"  age:       {_days_text(summary.age_days)} old, "
             f"last activity {_days_text(summary.updated_days)} ago",
             f"  comments:  {issue.comments}",
             f"  assignees: {issue.assignees}",
             f"  score:     {summary.score}/100 — {'; '.join(summary.reasons) or 'no scoring signals'}"]
    for flag in summary.flags:
        lines.append(f"  flag:      {flag}")
    lines += ["", f"Verdict: {summary.verdict} — {summary.verdict_reason}"]
    return "\n".join(lines)
