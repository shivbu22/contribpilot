"""pr-check: validate a PR title/body draft before you open it.

Maintainers triage fast. A PR that links its issue, says how it was
tested, and keeps the title readable gets reviewed; one that doesn't
gets ignored or bounced back. This checks the draft locally so the
feedback loop is seconds, not days.

Rules (each reported pass/fail):
    Title present ............ non-empty title
    Title length ............. <= 72 chars (readable in lists/logs)
    Closes link .............. body contains "Closes #N" / "Fixes #N" /
                               "Resolves #N" (any case)
    How-tested section ....... body has a "How tested" / "Testing" /
                               "Test plan" heading (or that phrase)
    Body substance ........... body >= 40 non-whitespace chars
    Body length .............. body <= 8000 chars
    No placeholders .......... no WIP / TODO / TBD / FIXME in title or body

Exit code 0 when every rule passes, 1 otherwise — so it works in a
pre-push hook or CI step. ``--json`` prints machine-readable output.
"""
from __future__ import annotations
import json
import re
from dataclasses import dataclass, field

TITLE_MAX = 72
BODY_MIN = 40
BODY_MAX = 8000

_CLOSES_RE = re.compile(r"(?i)\b(?:closes?|fix(?:es|ed)?|resolves?|resolved)\s+#\d+")
_TESTED_RE = re.compile(
    r"(?im)^\s*#{0,3}\s*(how\s+(it\s+was\s+)?tested|testing|test\s+plan|verification)\b"
)
_PLACEHOLDER_RE = re.compile(r"(?i)\b(?:WIP|TODO|TBD|FIXME)\b")


@dataclass
class Rule:
    name: str
    passed: bool
    detail: str


@dataclass
class PrCheckResult:
    passed: bool
    rules: list[Rule] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"passed": self.passed,
                "rules": [{"name": r.name, "passed": r.passed,
                           "detail": r.detail} for r in self.rules]}


def check_pr(title: str, body: str) -> PrCheckResult:
    """Validate a PR title/body draft. Pure function — no I/O."""
    title = (title or "").strip()
    body = (body or "").strip()
    rules: list[Rule] = []

    if title:
        rules.append(Rule("Title present", True, f"{len(title)} chars"))
    else:
        rules.append(Rule("Title present", False, "title is empty"))

    if not title:
        rules.append(Rule("Title length", False, "no title to measure"))
    elif len(title) <= TITLE_MAX:
        rules.append(Rule("Title length", True, f"{len(title)} <= {TITLE_MAX} chars"))
    else:
        rules.append(Rule("Title length", False,
                          f"{len(title)} chars exceeds {TITLE_MAX}"))

    match = _CLOSES_RE.search(body)
    if match:
        rules.append(Rule("Closes link", True, f"found {match.group(0)!r}"))
    else:
        rules.append(Rule("Closes link", False,
                          "no 'Closes #N' / 'Fixes #N' / 'Resolves #N' in body"))

    if _TESTED_RE.search(body):
        rules.append(Rule("How-tested section", True, "testing section present"))
    else:
        rules.append(Rule("How-tested section", False,
                          "no 'How tested' / 'Testing' / 'Test plan' heading"))

    non_ws = len(re.sub(r"\s", "", body))
    if non_ws >= BODY_MIN:
        rules.append(Rule("Body substance", True, f"{non_ws} non-space chars"))
    else:
        rules.append(Rule("Body substance", False,
                          f"only {non_ws} non-space chars (min {BODY_MIN})"))

    if len(body) <= BODY_MAX:
        rules.append(Rule("Body length", True, f"{len(body)} <= {BODY_MAX} chars"))
    else:
        rules.append(Rule("Body length", False,
                          f"{len(body)} chars exceeds {BODY_MAX}"))

    placeholder = _PLACEHOLDER_RE.search(title) or _PLACEHOLDER_RE.search(body)
    if placeholder:
        rules.append(Rule("No placeholders", False,
                          f"found {placeholder.group(0)!r} — fill it in first"))
    else:
        rules.append(Rule("No placeholders", True, "no WIP/TODO/TBD/FIXME"))

    return PrCheckResult(passed=all(r.passed for r in rules), rules=rules)


def format_report(result: PrCheckResult, title: str) -> str:
    lines = [f"pr-check: {title or '(no title)'} — "
             f"{'PASS' if result.passed else 'FAIL'}", ""]
    for r in result.rules:
        mark = "✓" if r.passed else "✗"
        lines.append(f"  {mark} {r.name:<20} {r.detail}")
    return "\n".join(lines)


def load_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()
