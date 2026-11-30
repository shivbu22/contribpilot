from __future__ import annotations
import argparse, json, sys
from .github_client import search_issues, DEMO_ISSUES
from .scoring import rank
from .tracker import add_claim, list_claims

def _fmt(ranked, fmt):
    if fmt == "json":
        return json.dumps([{"title": i.title, "url": i.url, "repo": i.repo, "score": s, "reasons": r} for i, s, r in ranked], indent=2)
    if fmt == "markdown":
        lines = ["| Score | Issue | Repo | Why |", "|---:|---|---|---|"]
        for i, s, r in ranked:
            lines.append(f"| {s} | [{i.title}]({i.url}) | {i.repo} | {'; '.join(r)} |")
        return "\n".join(lines)
    return "\n".join(f"[{s:3d}] {i.title}\n      {i.url}  ({i.repo})" for i, s, r in ranked)

def main(argv=None):
    p = argparse.ArgumentParser(prog="contribpilot", description="Find open-source issues you can actually get merged.")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find"); f.add_argument("--language", default="python"); f.add_argument("--label", default="good first issue")
    f.add_argument("--limit", type=int, default=20); f.add_argument("--format", choices=["table","markdown","json"], default="table")
    f.add_argument("--demo", action="store_true", help="run on sample data, no network/token needed")
    c = sub.add_parser("claim"); c.add_argument("url"); c.add_argument("--note", default="")
    sub.add_parser("claims")
    pp = sub.add_parser("prep", help="generate a start pack for an issue URL")
    pp.add_argument("url"); pp.add_argument("--title", default="")
    rv = sub.add_parser("repo-vet", help="score a repo's contributor-friendliness")
    rv.add_argument("repo", help="owner/repo")
    rv.add_argument("--fixture", help="offline JSON fixture {community, repo}")
    rv.add_argument("--json", action="store_true", help="output machine-readable JSON")
    a = p.parse_args(argv)
    if a.cmd == "find":
        issues = DEMO_ISSUES if a.demo else search_issues(a.language, a.label, a.limit)
        print(_fmt(rank(issues), a.format)); return 0
    if a.cmd == "claim":
        add_claim(a.url, a.note); print(f"Claim tracked: {a.url}"); return 0
    if a.cmd == "prep":
        from .prep import prep_pack
        print(prep_pack(a.url, a.title)); return 0
    if a.cmd == "repo-vet":
        from .repo_vet import vet_repo, load_fixture, format_report
        data = load_fixture(a.fixture) if a.fixture else None
        result = vet_repo(a.repo, data=data)
        print(json.dumps(result.as_dict(), indent=2) if a.json else format_report(result))
        return 0
    if a.cmd == "claims":
        claims = list_claims()
        print("No claims yet. Run: contribpilot find" if not claims else "\n".join(f"- {c['url']} {c.get('note','')}" for c in claims)); return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
