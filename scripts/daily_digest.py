#!/usr/bin/env python3
"""Daily digest entrypoint used by the GitHub Action. Falls back to demo data offline."""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contribpilot.github_client import search_issues, DEMO_ISSUES
from contribpilot.scoring import rank

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--language", default="python"); ap.add_argument("--limit", type=int, default=15)
    a = ap.parse_args()
    try:
        issues = search_issues(a.language, limit=a.limit)
    except Exception as e:
        print(f"<!-- live search failed ({e}); showing sample -->", file=sys.stderr)
        issues = DEMO_ISSUES
    print("# Today's ranked issues\n")
    for i, s, r in rank(issues):
        print(f"- **{s}** [{i.title}]({i.url}) — {i.repo} — {'; '.join(r)}")
