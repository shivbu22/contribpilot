"""awesome-entry: print a ready-to-paste awesome-list entry line for a repo.

Awesome lists (in the sindresorhus/awesome style) have a strict entry
format — one line per project::

    - [Name](https://github.com/owner/repo) - Short description.

and a short list of house rules for the description. This module builds
that line from live GitHub data (repo name + description) and checks it
against the rules, auto-fixing what it safely can (trailing period,
whitespace) and warning about the rest instead of silently mangling your
words:

    description present ............ a repo with no description gets no entry
    single line .................... newlines are collapsed to spaces
    no leading "A"/"An" ............ awesome style drops the article
    ends with a period ............. added automatically when missing
    <= 120 characters .............. warn only — trimming your words is your call
    no "awesome" in the text ....... the list is awesome; the entry needn't say so
    doesn't just repeat the name ... "ContribPilot - ContribPilot" helps nobody

Fully testable offline: pass a fixture dict (same shape as the ``repo``
payload from the GitHub API) and no network is touched. The CLI accepts
``--fixture file.json`` for exactly that::

    contribpilot awesome-entry shivbu22/contribpilot
    contribpilot awesome-entry shivbu22/contribpilot --name ContribPilot --category "Developer Tools"
    contribpilot awesome-entry shivbu22/contribpilot --description "Finds good-first-issues ranked by merge probability." --json
"""
from __future__ import annotations
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .repo_vet import parse_repo

API = "https://api.github.com"

# Awesome lists like descriptions short; longer ones get a warning, not a cut.
MAX_DESCRIPTION_LEN = 120


@dataclass
class RuleCheck:
    rule: str
    passed: bool
    detail: str = ""


@dataclass
class AwesomeEntry:
    repo: str
    name: str
    url: str
    description: str
    line: str
    checks: list[RuleCheck] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    category: str | None = None

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def as_dict(self) -> dict:
        return {"repo": self.repo,
                "name": self.name,
                "url": self.url,
                "description": self.description,
                "line": self.line,
                "category": self.category,
                "passed": self.passed,
                "checks": [{"rule": c.rule, "passed": c.passed,
                            "detail": c.detail} for c in self.checks],
                "notes": list(self.notes)}

    def as_markdown(self) -> str:
        """The ready-to-paste entry line (plus suggested section, if given)."""
        if self.category:
            return f"### {self.category}\n\n{self.line}"
        return self.line


def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def _get(path: str) -> dict:
    req = urllib.request.Request(
        f"{API}{path}",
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
            raise ValueError(f"not found on GitHub: {path}") from e
        if e.code == 403:
            raise RuntimeError("GitHub rate limit hit (403). Set GITHUB_TOKEN and retry.") from e
        raise


def fetch_repo(owner_repo: str) -> dict:
    """Fetch the repo payload awesome-entry needs: {"repo": {...}}."""
    owner, repo = parse_repo(owner_repo)
    return {"repo": _get(f"/repos/{owner}/{repo}")}


def clean_description(raw: str | None) -> str:
    """Collapse a repo description to one trimmed line, no newlines."""
    if not raw:
        return ""
    return re.sub(r"\s+", " ", raw).strip()


def _ensure_period(text: str) -> tuple[str, bool]:
    """Add a trailing period when the description ends without punctuation."""
    if not text:
        return text, False
    if text[-1] in ".!?":
        return text, False
    return text + ".", True


def build_entry(owner_repo: str, data: dict | None = None,
                description: str | None = None, name: str | None = None,
                category: str | None = None) -> AwesomeEntry:
    """Build the awesome-list entry line for a repo.

    ``data`` is a fixture ({"repo": {...}}) for offline use; without it,
    the GitHub API is called. ``description`` overrides the repo's own
    description; ``name`` overrides the display name (default: repo name).
    """
    owner, repo = parse_repo(owner_repo)
    if data is None:
        data = fetch_repo(owner_repo)
    repo_data = data.get("repo") or {}
    display = (name or repo_data.get("name") or repo).strip()
    url = repo_data.get("html_url") or f"https://github.com/{owner}/{repo}"
    raw_desc = description if description is not None else repo_data.get("description")
    desc = clean_description(raw_desc)

    entry = AwesomeEntry(repo=f"{owner}/{repo}", name=display, url=url,
                         description=desc, line="", category=(category or None))

    if not desc:
        entry.checks.append(RuleCheck(
            "description present", False,
            "no description on the repo — pass --description to write one"))
        entry.line = f"- [{display}]({url}) - "
        return entry
    entry.checks.append(RuleCheck("description present", True))

    if raw_desc and raw_desc != desc:
        entry.notes.append("description collapsed to a single line")
    entry.checks.append(RuleCheck("single line", "\n" not in desc))

    lowered = desc.lower()
    article = lowered.startswith("a ") or lowered.startswith("an ")
    entry.checks.append(RuleCheck(
        "no leading A/An", not article,
        "awesome style drops the leading article — reword to start with a verb or the project name"
        if article else ""))

    desc, added = _ensure_period(desc)
    if added:
        entry.notes.append("added missing trailing period")
    entry.description = desc
    entry.checks.append(RuleCheck("ends with a period", True))

    too_long = len(desc) > MAX_DESCRIPTION_LEN
    entry.checks.append(RuleCheck(
        f"description <= {MAX_DESCRIPTION_LEN} chars", not too_long,
        f"{len(desc)} chars — awesome lists favour short descriptions; tighten it yourself"
        if too_long else f"{len(desc)} chars"))

    has_awesome = "awesome" in lowered
    entry.checks.append(RuleCheck(
        "no 'awesome' in description", not has_awesome,
        "the list is awesome; the entry needn't say so"
        if has_awesome else ""))

    repeats_name = lowered.startswith(display.lower())
    entry.checks.append(RuleCheck(
        "doesn't just repeat the name", not repeats_name,
        "description starts with the project name — say what it does instead"
        if repeats_name else ""))

    entry.line = f"- [{display}]({url}) - {desc}"
    return entry


def load_fixture(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "repo" not in data:
        raise ValueError("fixture must be a JSON object with a 'repo' key")
    return data


def format_report(entry: AwesomeEntry) -> str:
    lines = [f"awesome-entry: {entry.repo}", ""]
    if entry.description:
        lines.append("Paste into the awesome list:")
        lines.append("")
        lines.append(entry.as_markdown())
        lines.append("")
    else:
        lines.append("No entry line — the repo has no description.")
        lines.append("")
    for c in entry.checks:
        mark = "pass" if c.passed else "FAIL"
        lines.append(f"  [{mark}] {c.rule}" + (f" — {c.detail}" if c.detail else ""))
    for note in entry.notes:
        lines.append(f"  note: {note}")
    if not entry.passed:
        lines.append("")
        lines.append("Fix the FAIL lines above before submitting — most awesome lists reject on these.")
    return "\n".join(lines)
