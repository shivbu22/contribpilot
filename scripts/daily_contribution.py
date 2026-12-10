#!/usr/bin/env python3
"""Daily contribution automation.

Each run:
1. Live-searches GitHub for beginner issues (Python), spam-filtered,
   trying fallback pools (widened star floor, then "help wanted") when
   the primary pool has no fresh issues left.
2. Dedupes against every previous day (daily/index.json) so you never get repeats.
3. Ranks by merge probability, writes daily/<YYYY-MM-DD>.md with the top 10.
4. Builds a prep pack for the #1 pick: branch name, claim comment, PR checklist.
5. Prints a 3-line summary. Committing/pushing is handled by the caller/cron.
"""
import argparse, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contribpilot.github_client import DEMO_ISSUES, search_with_fallbacks
from contribpilot.scoring import rank

ROOT = Path(__file__).resolve().parents[1]
DAILY = ROOT / "daily"

def slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:48].strip("-")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--language", default="python")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    ist = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(ist).strftime("%Y-%m-%d")
    DAILY.mkdir(exist_ok=True)
    index_path = DAILY / "index.json"
    seen = set(json.loads(index_path.read_text())) if index_path.exists() else set()
    if a.demo:
        issues = [i for i in DEMO_ISSUES if i.url not in seen]
        pool_note = "demo pool"
    else:
        issues, pool_note = search_with_fallbacks(a.language, seen, limit=a.limit)
    ranked = rank(issues)[:10]
    if not ranked:
        print(f"No fresh issues today ({pool_note}).")
        return 0
    top, top_score, top_reasons = ranked[0]
    lines = [f"# Contribution digest — {today}", "",
             f"Top pick scores **{top_score}/100**. Full prep pack below the list.", ""]
    if pool_note != "good first issue, stars>=50":
        lines += [f"> Note: the primary pool (good first issue, Python, stars>=50) returned no fresh issues — today's pool is **{pool_note}** (same label and language).", ""]
    lines += ["| Score | Issue | Repo | Why |", "|---:|---|---|---|"]
    for i, s, r in ranked:
        lines.append(f"| {s} | [{i.title}]({i.url}) | {i.repo} | {'; '.join(r)} |")
    lines += ["", f"## Project of the day: {top.title}", "",
              f"- Issue: {top.url}", f"- Repo: {top.repo}", f"- Score: {top_score} — {'; '.join(top_reasons)}",
              f"- Suggested branch: `fix/{slug(top.title)}`",
              "", "### Claim comment (post this first, in your own words if you edit it)",
              f"> Hi, I'd like to work on this. I'll open a draft PR shortly — please let me know if someone else is already on it.",
              "", "### PR checklist",
              "- [ ] Read the repo's CONTRIBUTING.md and code of conduct",
              "- [ ] Fork + clone, create the branch above",
              "- [ ] Reproduce / locate the exact file before editing",
              "- [ ] Smallest change that fixes the issue; add/update a test if the repo has tests",
              "- [ ] Run the repo's own checks locally",
              "- [ ] PR body: what changed, how tested, `Closes <issue-number>`",
              "- [ ] Reply to review comments within 24h", ""]
    (DAILY / f"{today}.md").write_text("\n".join(lines))
    seen.update(i.url for i, _, _ in ranked)
    index_path.write_text(json.dumps(sorted(seen), indent=1))
    print(f"{today}: {len(ranked)} fresh issues. Top pick ({top_score}): {top.title} — {top.url}")
    print(f"Digest: daily/{today}.md")
    return 0

if __name__ == "__main__":
    sys.exit(main())
