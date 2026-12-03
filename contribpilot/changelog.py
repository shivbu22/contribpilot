"""changelog: generate a changelog grouped by commit type from a local git log.

Reads ``git log`` from a local repo (no network, no token) and groups
commits the way a reader expects:

    Features ......... ``feat:`` / ``feat(scope):``
    Bug fixes ........ ``fix:`` / ``fix(scope):``
    Documentation .... ``docs:`` / ``docs(scope):``
    Other ............ everything else (chore, refactor, test, ...)

Anything without a conventional-commit prefix lands in Other rather
than being silently dropped, so the changelog never loses history.
Run it on this repo to see it work::

    contribpilot changelog
    contribpilot changelog ~/code/some-project --since 2026-01-01 --output CHANGELOG.md
"""
from __future__ import annotations
import re
import subprocess
from dataclasses import dataclass, field

# Group order is the output order; keep feat first, Other last.
GROUPS = ("feat", "fix", "docs", "other")
GROUP_TITLES = {
    "feat": "Features",
    "fix": "Bug fixes",
    "docs": "Documentation",
    "other": "Other",
}

_TYPE_RE = re.compile(r"^(?P<type>[a-z]+)(?:\([^)]*\))?(?P<bang>!)?:\s*(?P<subject>.+)$")
_RECORD_SEP = "\x1e"
_FIELD_SEP = "\x1f"


@dataclass
class Commit:
    hash: str
    date: str  # YYYY-MM-DD
    subject: str

    @property
    def short_hash(self) -> str:
        return self.hash[:7]

    @property
    def group(self) -> str:
        return classify(self.subject)


@dataclass
class Changelog:
    commits: list[Commit] = field(default_factory=list)
    since: str | None = None
    until: str | None = None
    title: str = "Changelog"

    def groups(self) -> dict[str, list[Commit]]:
        """Commits bucketed by type, in display order, empty groups dropped."""
        out: dict[str, list[Commit]] = {g: [] for g in GROUPS}
        for c in self.commits:
            out[c.group].append(c)
        return {g: cs for g, cs in out.items() if cs}

    def as_markdown(self) -> str:
        lines = [f"# {self.title}", ""]
        if self.commits:
            span = self.commits[-1].date
            if self.commits[0].date != span:
                span = f"{self.commits[-1].date} — {self.commits[0].date}"
            lines.append(f"{len(self.commits)} commit(s), {span}.")
            lines.append("")
        else:
            lines.append("No commits in range.")
            return "\n".join(lines)
        for group, commits in self.groups().items():
            lines.append(f"## {GROUP_TITLES[group]}")
            lines.append("")
            for c in commits:
                lines.append(f"- {c.subject} ({c.short_hash})")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"


def classify(subject: str) -> str:
    """Map a commit subject to one of feat/fix/docs/other.

    Conventional-commit prefixes win; a bare ``feat``/``fix``/``docs``
    word at the start (``Fix login crash``) counts too. Anything else
    is ``other`` — never dropped.
    """
    text = (subject or "").strip()
    m = _TYPE_RE.match(text)
    if m and m.group("type") in ("feat", "fix", "docs"):
        return m.group("type")
    first = re.split(r"[\s:]", text, maxsplit=1)[0].lower() if text else ""
    if first in ("feat", "feature", "fix", "fixes", "fixed", "docs", "doc"):
        return {"feature": "feat", "fixes": "fix", "fixed": "fix",
                "doc": "docs"}.get(first, first)
    return "other"


def parse_log(text: str) -> list[Commit]:
    """Parse ``git log --pretty=format:%H%x1f%as%x1f%s%x1e`` output."""
    commits: list[Commit] = []
    for record in text.split(_RECORD_SEP):
        record = record.strip("\n")
        if not record.strip():
            continue
        parts = record.split(_FIELD_SEP)
        if len(parts) != 3:
            continue
        h, date, subject = (p.strip() for p in parts)
        if h and subject:
            commits.append(Commit(hash=h, date=date, subject=subject))
    return commits


def git_log(repo: str = ".", since: str | None = None,
            until: str | None = None, max_count: int | None = None) -> list[Commit]:
    """Run ``git log`` in ``repo`` and return parsed commits, newest first."""
    cmd = ["git", "-C", repo, "log",
           "--pretty=format:%H%x1f%as%x1f%s%x1e", "--date=short"]
    if since:
        cmd.append(f"--since={since}")
    if until:
        cmd.append(f"--until={until}")
    if max_count:
        cmd += ["-n", str(max_count)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except FileNotFoundError as exc:
        raise RuntimeError("git is not installed or not on PATH") from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"git log failed in {repo!r}: {(proc.stderr or proc.stdout).strip()}")
    return parse_log(proc.stdout)


def build_changelog(repo: str = ".", since: str | None = None,
                    until: str | None = None, title: str = "Changelog") -> Changelog:
    """Full pipeline: read the log, classify, return a renderable Changelog."""
    commits = git_log(repo, since=since, until=until)
    return Changelog(commits=commits, since=since, until=until, title=title)
