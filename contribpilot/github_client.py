"""GitHub Search API client using only the stdlib (urllib). No dependencies."""
from __future__ import annotations
import json, os, urllib.parse, urllib.request
from .scoring import Issue
from .filters import filter_issues

API = "https://api.github.com/search/issues"

# Search pools tried in order by search_with_fallbacks(). The primary pool
# (good first issue, stars>=50) goes dry once its results are all in the
# digest index; the later pools keep the daily digest flowing instead of
# returning an empty day.
POOLS: list[tuple[str, int, str]] = [
    ("good first issue", 50, "good first issue, stars>=50"),
    ("good first issue", 10, "good first issue, stars>=10 (widened pool)"),
    ("help wanted", 50, "help wanted, stars>=50 (fallback label)"),
]

def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

def search_issues(language: str = "python", label: str = "good first issue",
                  limit: int = 20, min_stars: int = 50) -> list[Issue]:
    q = f'is:issue is:open label:"{label}" language:{language} stars:>={min_stars} no:assignee'
    url = f"{API}?{urllib.parse.urlencode({'q': q, 'per_page': min(limit, 100), 'sort': 'updated', 'order': 'desc'})}"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "contribpilot/0.1"})
    tok = _token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    out = []
    for it in data.get("items", [])[:limit]:
        repo_url = it.get("repository_url", "")
        repo = repo_url.rsplit("/repos/", 1)[-1] if "/repos/" in repo_url else repo_url
        out.append(Issue(
            title=it.get("title", ""), url=it.get("html_url", ""), repo=repo,
            labels=[l.get("name", "") for l in it.get("labels", [])],
            assignees=len(it.get("assignees") or []), comments=it.get("comments", 0),
            created_at=it.get("created_at", ""), updated_at=it.get("updated_at", ""),
            repo_stars=0,  # search API does not return repo stars here; scoring works without it
            body=it.get("body") or "",
        ))
    return out

def search_with_fallbacks(language: str = "python", seen: frozenset | set = frozenset(),
                         limit: int = 30, pools: list[tuple[str, int, str]] | None = None,
                         ) -> tuple[list[Issue], str]:
    """Search pools in order; return the first pool with fresh (unseen,
    spam-filtered) issues, plus a note naming the pool used.

    Returns ([], note) when every pool is dry, so the caller can report
    the exhaustion honestly instead of silently writing an empty digest.
    """
    for label, min_stars, note in (pools if pools is not None else POOLS):
        issues = search_issues(language, label=label, limit=limit, min_stars=min_stars)
        fresh = [i for i in filter_issues(issues) if i.url not in seen]
        if fresh:
            return fresh, note
    return [], ("all pools exhausted (good first issue stars>=50, "
                "good first issue stars>=10, help wanted stars>=50)")

DEMO_ISSUES = [
    Issue(title="Fix typo in quickstart example", url="https://github.com/example/awesome-tool/issues/12",
          repo="example/awesome-tool", labels=["good first issue", "documentation"], comments=1,
          created_at="2026-11-20T10:00:00Z", updated_at="2026-11-27T10:00:00Z", repo_stars=2400,
          body="The quickstart example uses a removed flag. " * 8),
    Issue(title="Add --json output to list command", url="https://github.com/example/data-cli/issues/88",
          repo="example/data-cli", labels=["help wanted"], comments=5,
          created_at="2026-10-01T10:00:00Z", updated_at="2026-11-10T10:00:00Z", repo_stars=850,
          body="Users want machine-readable output."),
    Issue(title="Refactor core parser (large)", url="https://github.com/example/mega/issues/1",
          repo="example/mega", labels=["enhancement"], assignees=2, comments=34,
          created_at="2025-01-01T10:00:00Z", updated_at="2026-11-27T10:00:00Z", repo_stars=90000, body="Big."),
]
