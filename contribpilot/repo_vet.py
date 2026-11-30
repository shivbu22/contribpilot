"""repo-vet: score a repo's contributor-friendliness (0-100).

Before you claim an issue, check whether the repo actually welcomes
first-timers. One GitHub API call (the community profile endpoint) plus the
repo endpoint tells you most of it: CONTRIBUTING.md, code of conduct,
issue/PR templates, license, README, description, recent activity, and
whether issues are even open for business.

Fully testable offline: pass a fixture dict (same shape as the two API
payloads) and no network is touched. The CLI accepts ``--fixture file.json``
for exactly that.

Scoring (100 points total):
    CONTRIBUTING.md .......... 20
    Code of conduct .......... 10
    Issue template(s) ........ 10
    PR template .............. 10
    License .................. 10
    README ...................  5
    Description ..............  5
    Pushed in last 30d ....... 20  (31-90d: 10, older: 0)
    Issues open & enabled .... 10
"""
from __future__ import annotations
import json, os, urllib.error, urllib.parse, urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

API = "https://api.github.com"

# (label, points, detail when present, detail when missing)
_FILE_CHECKS = [
    ("CONTRIBUTING.md", 20, "contributing guide present", "no CONTRIBUTING.md"),
    ("Code of conduct", 10, "code of conduct present", "no code of conduct"),
    ("Issue template", 10, "issue template(s) present", "no issue template"),
    ("PR template", 10, "pull request template present", "no PR template"),
    ("License", 10, "license present", "no license file"),
    ("README", 5, "README present", "no README"),
    ("Description", 5, "repo description present", "no description"),
]
_FILE_KEYS = ["contributing", "code_of_conduct", "issue_template",
              "pull_request_template", "license", "readme", "description"]


@dataclass
class Check:
    label: str
    points: int
    passed: bool
    detail: str


@dataclass
class VetResult:
    repo: str
    score: int
    verdict: str
    checks: list[Check] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"repo": self.repo, "score": self.score, "verdict": self.verdict,
                "checks": [{"label": c.label, "points": c.points,
                            "passed": c.passed, "detail": c.detail} for c in self.checks]}


def verdict_for(score: int) -> str:
    if score >= 75:
        return "Welcoming — good place for a first PR"
    if score >= 50:
        return "Mixed — workable, expect some friction"
    return "Cold — expect slow review or silence"


def _age_days(iso: str, now: datetime) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0.0, (now - dt).total_seconds() / 86400)


def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def _get(path: str) -> dict:
    req = urllib.request.Request(
        f"{API}{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "contribpilot/0.1"})
    tok = _token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"repo not found on GitHub: {path}") from e
        if e.code == 403:
            raise RuntimeError("GitHub rate limit hit (403). Set GITHUB_TOKEN and retry.") from e
        raise


def fetch_repo_data(owner_repo: str) -> dict:
    """Fetch the two API payloads for a repo. Returns {"community": ..., "repo": ...}."""
    owner, repo = parse_repo(owner_repo)
    return {"community": _get(f"/repos/{owner}/{repo}/community/profile"),
            "repo": _get(f"/repos/{owner}/{repo}")}


def parse_repo(owner_repo: str) -> tuple[str, str]:
    parts = owner_repo.strip().split("/")
    if len(parts) != 2 or not all(p.strip() for p in parts):
        raise ValueError(f"expected owner/repo, got: {owner_repo!r}")
    return parts[0].strip(), parts[1].strip()


def vet_repo(owner_repo: str, data: dict | None = None,
             now: datetime | None = None) -> VetResult:
    """Score contributor-friendliness. ``data`` is a fixture ({"community", "repo"})
    for offline use; without it, the GitHub API is called."""
    owner, repo = parse_repo(owner_repo)
    now = now or datetime.now(timezone.utc)
    if data is None:
        data = fetch_repo_data(owner_repo)
    community = data.get("community") or {}
    repo_data = data.get("repo") or {}
    files = community.get("files") or {}

    checks: list[Check] = []
    score = 0
    for (label, points, ok_detail, miss_detail), key in zip(_FILE_CHECKS, _FILE_KEYS):
        present = bool(files.get(key))
        checks.append(Check(label, points if present else 0, present,
                            ok_detail if present else miss_detail))
        score += points if present else 0

    pushed = _age_days(repo_data.get("pushed_at") or "", now)
    if pushed is not None and pushed <= 30:
        checks.append(Check("Recent activity", 20, True,
                            f"pushed {int(pushed)}d ago"))
        score += 20
    elif pushed is not None and pushed <= 90:
        checks.append(Check("Recent activity", 10, True,
                            f"pushed {int(pushed)}d ago"))
        score += 10
    else:
        checks.append(Check("Recent activity", 0, False,
                            "no push in 90d (or unknown)"))

    open_issues = repo_data.get("open_issues_count")
    has_issues = repo_data.get("has_issues", True)
    if repo_data.get("archived"):
        checks.append(Check("Issues open", 0, False, "repo is archived"))
    elif has_issues and isinstance(open_issues, int) and open_issues > 0:
        checks.append(Check("Issues open", 10, True,
                            f"{open_issues} open issue(s)"))
        score += 10
    else:
        checks.append(Check("Issues open", 0, False,
                            "issues disabled or none open"))

    score = min(score, 100)
    return VetResult(repo=f"{owner}/{repo}", score=score,
                     verdict=verdict_for(score), checks=checks)


def load_fixture(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "community" not in data and "repo" not in data:
        raise ValueError("fixture must be a JSON object with 'community' and/or 'repo' keys")
    return data


def format_report(result: VetResult) -> str:
    lines = [f"repo-vet: {result.repo} — {result.score}/100",
             f"Verdict: {result.verdict}", ""]
    for c in result.checks:
        mark = "✓" if c.passed else "✗"
        lines.append(f"  {mark} {c.label:<18} +{c.points:<3} {c.detail}")
    return "\n".join(lines)
