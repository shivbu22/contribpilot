"""Merge-probability scoring. Pure functions, no network, fully testable.

Most finders rank by stars. That sends beginners into mega-repos where
their PR competes with 10 others. This scores *can I actually get merged?*
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone

GOOD_LABELS = {"good first issue", "help wanted", "good-first-issue", "beginner friendly", "documentation"}

@dataclass
class Issue:
    title: str
    url: str
    repo: str
    labels: list[str] = field(default_factory=list)
    assignees: int = 0
    comments: int = 0
    created_at: str = ""
    updated_at: str = ""
    repo_stars: int = 0
    body: str = ""

def _age_days(iso: str, now: datetime) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0.0, (now - dt).total_seconds() / 86400)

def score_issue(issue: Issue, now: datetime | None = None) -> tuple[int, list[str]]:
    now = now or datetime.now(timezone.utc)
    score, reasons = 0, []
    if issue.assignees == 0:
        score += 20; reasons.append("unassigned (+20)")
    labels = {l.lower() for l in issue.labels}
    if labels & GOOD_LABELS:
        score += 20; reasons.append("beginner label (+20)")
    if issue.comments <= 3:
        score += 15; reasons.append("low competition, <=3 comments (+15)")
    elif issue.comments <= 7:
        score += 8; reasons.append("some discussion (+8)")
    upd = _age_days(issue.updated_at, now)
    if upd is not None:
        if upd <= 7: score += 15; reasons.append("active in last 7d (+15)")
        elif upd <= 30: score += 8; reasons.append("active in last 30d (+8)")
    age = _age_days(issue.created_at, now)
    if age is not None and 2 <= age <= 60:
        score += 10; reasons.append("fresh but settled, 2-60d old (+10)")
    if 100 <= issue.repo_stars <= 10000:
        score += 10; reasons.append("repo sweet spot 100-10k stars (+10)")
    elif issue.repo_stars > 10000:
        score += 4; reasons.append("big repo, more competition (+4)")
    if issue.body and len(issue.body) >= 200:
        score += 10; reasons.append("detailed description (+10)")
    return min(score, 100), reasons

def rank(issues: list[Issue], now: datetime | None = None) -> list[tuple[Issue, int, list[str]]]:
    scored = [(i, *score_issue(i, now)) for i in issues]
    return sorted(scored, key=lambda x: x[1], reverse=True)
