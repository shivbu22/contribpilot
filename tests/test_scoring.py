from datetime import datetime, timezone
from contribpilot.scoring import Issue, score_issue, rank
from contribpilot.github_client import DEMO_ISSUES

NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)

def test_beginner_issue_scores_high():
    i = Issue(title="x", url="u", repo="a/b", labels=["good first issue"], comments=1,
              created_at="2026-11-20T10:00:00Z", updated_at="2026-11-27T10:00:00Z",
              repo_stars=2000, body="detailed " * 30)
    s, _ = score_issue(i, NOW)
    assert s >= 80

def test_crowded_assigned_issue_scores_low():
    i = Issue(title="x", url="u", repo="a/b", labels=[], assignees=2, comments=40,
              created_at="2025-01-01T10:00:00Z", updated_at="2026-01-01T10:00:00Z", repo_stars=90000, body="x")
    s, _ = score_issue(i, NOW)
    assert s < 30

def test_demo_ranking_puts_easiest_first():
    ranked = rank(DEMO_ISSUES, NOW)
    assert ranked[0][0].title.startswith("Fix typo")
    assert ranked[-1][0].title.startswith("Refactor")

def test_score_capped_at_100():
    i = Issue(title="x", url="u", repo="a/b", labels=["good first issue"], comments=0,
              created_at="2026-11-20T10:00:00Z", updated_at="2026-11-27T10:00:00Z",
              repo_stars=500, body="detailed " * 50)
    s, _ = score_issue(i, NOW)
    assert s <= 100
