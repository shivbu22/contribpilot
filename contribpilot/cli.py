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
    pc = sub.add_parser("pr-check", help="validate a PR title/body draft")
    pc.add_argument("--title", default="", help="PR title (or --title-file)")
    pc.add_argument("--title-file", help="file containing the PR title")
    pc.add_argument("--body", default="", help="PR body (or --body-file)")
    pc.add_argument("--body-file", help="file containing the PR body")
    pc.add_argument("--json", action="store_true", help="output machine-readable JSON")
    ch = sub.add_parser("changelog", help="generate a changelog from a local git log")
    ch.add_argument("path", nargs="?", default=".", help="repo path (default: .)")
    ch.add_argument("--since", default=None, help="only commits on/after YYYY-MM-DD")
    ch.add_argument("--until", default=None, help="only commits on/before YYYY-MM-DD")
    ch.add_argument("--title", default="Changelog", help="changelog heading")
    ch.add_argument("--output", help="write to FILE instead of stdout")
    bd = sub.add_parser("badges", help="print README badge markdown (CI, license, python version)")
    bd.add_argument("repo", help="owner/repo")
    bd.add_argument("--workflow", help="force this workflow file for the CI badge")
    bd.add_argument("--fixture", help="offline JSON fixture {repo, workflows, pyproject, setup_cfg}")
    bd.add_argument("--json", action="store_true", help="output machine-readable JSON")
    la = sub.add_parser("license-add", help="print a full MIT or Apache-2.0 license text with holder/year filled")
    la.add_argument("license", help="mit or apache-2.0 (apache / apache2 also work)")
    la.add_argument("--holder", default=None, help="copyright holder name (required)")
    la.add_argument("--year", type=int, default=None, help="copyright year (default: current year)")
    la.add_argument("--output", help="write to FILE instead of stdout (refuses to overwrite unless --force)")
    la.add_argument("--force", action="store_true", help="overwrite an existing --output file")
    la.add_argument("--json", action="store_true", help="output machine-readable JSON")
    tr = sub.add_parser("triage", help="summarise an issue and give a worth-claiming verdict")
    tr.add_argument("ref", help="owner/repo#123 or https://github.com/owner/repo/issues/123")
    tr.add_argument("--file", help="offline issue JSON export instead of a live fetch")
    tr.add_argument("--json", action="store_true", help="output machine-readable JSON")
    st = sub.add_parser("streak", help="report claim/contribution streak and totals from the claim tracker")
    st.add_argument("--file", help="read claims from this tracker file instead of the default")
    st.add_argument("--json", action="store_true", help="output machine-readable JSON")
    ae = sub.add_parser("awesome-entry", help="print a ready-to-paste awesome-list entry line for a repo")
    ae.add_argument("repo", help="owner/repo")
    ae.add_argument("--description", help="override the repo description")
    ae.add_argument("--name", help="display name (default: repo name)")
    ae.add_argument("--category", help="suggested awesome-list section heading")
    ae.add_argument("--fixture", help="offline JSON fixture {repo}")
    ae.add_argument("--json", action="store_true", help="output machine-readable JSON")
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
    if a.cmd == "pr-check":
        from .pr_check import check_pr, load_text, format_report
        title = load_text(a.title_file) if a.title_file else a.title
        body = load_text(a.body_file) if a.body_file else a.body
        result = check_pr(title, body)
        print(json.dumps(result.as_dict(), indent=2) if a.json
              else format_report(result, title))
        return 0 if result.passed else 1
    if a.cmd == "changelog":
        from .changelog import build_changelog
        try:
            cl = build_changelog(a.path, since=a.since, until=a.until, title=a.title)
        except RuntimeError as exc:
            print(f"changelog: {exc}", file=sys.stderr)
            return 1
        text = cl.as_markdown()
        if a.output:
            with open(a.output, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"Wrote {a.output} ({len(cl.commits)} commits)")
        else:
            print(text, end="")
        return 0
    if a.cmd == "badges":
        from .badges import badges_for, load_fixture, format_report
        data = load_fixture(a.fixture) if a.fixture else None
        result = badges_for(a.repo, data=data, workflow=a.workflow)
        print(json.dumps(result.as_dict(), indent=2) if a.json else format_report(result))
        return 0
    if a.cmd == "license-add":
        from .license_add import (default_year, format_report, normalize_license,
                                  render_license, write_license)
        try:
            if not a.holder:
                raise ValueError("holder is required (e.g. --holder 'Shivam Yadav')")
            canonical = normalize_license(a.license)
            year = default_year() if a.year is None else a.year
            text = render_license(canonical, a.holder, year)
        except ValueError as exc:
            print(f"license-add: {exc}", file=sys.stderr)
            return 1
        if a.output:
            try:
                info = write_license(a.output, canonical, a.holder, year, force=a.force)
            except (ValueError, FileExistsError) as exc:
                print(f"license-add: {exc}", file=sys.stderr)
                return 1
            if a.json:
                print(json.dumps({**info, "text": text}, indent=2))
            else:
                print(f"Wrote {info['path']} ({canonical}, {a.holder.strip()}, {year})")
            return 0
        if a.json:
            print(json.dumps({"license": canonical, "holder": a.holder.strip(),
                              "year": year, "text": text}, indent=2))
        else:
            print(format_report(canonical, a.holder, year, text), end="")
        return 0
    if a.cmd == "triage":
        from .triage import format_report, load_export, triage_issue
        try:
            data = load_export(a.file) if a.file else None
            result = triage_issue(a.ref, data=data)
        except (ValueError, RuntimeError, OSError) as exc:
            print(f"triage: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result.as_dict(), indent=2) if a.json
              else format_report(result))
        return 0
    if a.cmd == "streak":
        from .streak import build_report, format_report, load_claims
        try:
            claims = load_claims(a.file)
        except (ValueError, OSError) as exc:
            print(f"streak: {exc}", file=sys.stderr)
            return 1
        report = build_report(claims)
        print(json.dumps(report.as_dict(), indent=2) if a.json
              else format_report(report))
        return 0
    if a.cmd == "awesome-entry":
        from .awesome_entry import build_entry, format_report, load_fixture
        try:
            data = load_fixture(a.fixture) if a.fixture else None
            entry = build_entry(a.repo, data=data, description=a.description,
                                name=a.name, category=a.category)
        except (ValueError, RuntimeError, OSError) as exc:
            print(f"awesome-entry: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(entry.as_dict(), indent=2) if a.json
              else format_report(entry))
        return 0 if entry.passed else 1
    if a.cmd == "claims":
        claims = list_claims()
        print("No claims yet. Run: contribpilot find" if not claims else "\n".join(f"- {c['url']} {c.get('note','')}" for c in claims)); return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
