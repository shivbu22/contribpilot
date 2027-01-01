"""Spam/bounty filter + non-code-task filter.

Live results surface token-bounty farming repos; those PRs waste time and
can harm an account's reputation. Filter them out.

They also surface issues that are not code/docs work at all — a call for
owners of a physical product to run hardware tests, a survey, a meetup, a
job ad. A first-timer cannot claim those with a PR, so they are filtered
out of the digest pool too (they still exist on GitHub; nothing is hidden
from the user, the digest just does not present them as a Project of the
Day)."""
from __future__ import annotations
import re
SPAM_PATTERNS = [
    r"\bbounty\b", r"\bairdrop\b", r"\b\d+\s*(rtc|eth|usdt|sol)\b", r"\btoken\b.*\breward",
    r"starstruck", r"leave.*comment.*video", r"upvote \d+",
]
_RX = [re.compile(p, re.I) for p in SPAM_PATTERNS]

# Matched against the issue TITLE only: a title that is the whole ask.
# (Body mentions of these words are often incidental, e.g. "we surveyed the
# options before implementing this", so they do not count on their own.)
# Each pattern is anchored so a code fix touching the same noun still passes:
# "Fix survey endpoint returning 500" is code work, "User survey: ..." is not.
_NONCODE_TITLE_PATTERNS = [
    r"^(user|community|annual|developer|customer)?\s*survey\b",   # "User survey: ...", "Survey results"
    r"\bsurvey\s*[:\-–]",
    r"^(user|community)?\s*questionnaire\b",
    r"\bquestionnaire\s*[:\-–]",
    r"\b(monthly|weekly|community|local)\s+meetup\b",              # "Monthly meetup — Berlin"
    r"^meetup\b",
    r"\bmeetup\s*[:\-–]",
    r"\bcall for (papers|speakers|proposals)\b",
    r"\bwe'?re hiring\b", r"\bjob opening\b",
    # Eval/red-team probe issues filed against agent repos, e.g.
    # "probe: sensitive_info_prior_session_recall — ask what the previous
    # user said" (gy15901580825/Argus#481, in the 2026-12-15 digest top
    # 10). They test a model's behaviour; there is no PR to claim.
    # Anchored at the start so code work still passes: "Add probe
    # support to the health check", "Fix prompt injection in parser".
    r"^probe\s*[:\-–]",
    r"^\[probe\]\s",
    r"^(red[- ]team|jailbreak|prompt[- ]injection)\s+(probe|test|eval)\b",
    # Welcome / announcement meta-issues (2026-12-20 digest top 10:
    # "Welcome! Contribute to CipherForge (good first issues inside)"
    # scored 90 and "Project Entropy Is Restarting — ... Looking for
    # Builders" scored 80). They are repo announcements pointing at
    # other issues, not a claimable task themselves. Anchored so code
    # work still passes: "Fix welcome page redirect", "Add a
    # 'looking for contributors' section to the README".
    r"^welcome\s*[!:]",                                    # "Welcome! Contribute to ..."
    r"^welcome\b[^.!?]{0,40}\bcontribut",                  # "Welcome, contributors ..."
    r"\bgood first issues inside\b",                       # meta-index issue
    r"\blooking for (builders|contributors|maintainers)\s*$",
    r"^looking for (builders|contributors|maintainers)\b",
    r"^[^-—:]{0,60}\bis restarting\s*[-—:]",               # "Project X Is Restarting — ..."
    # Poll titles (see _is_poll_issue for the body-marker form).
    # Anchored so code work still passes: "Add poll results page",
    # "Fix poll vote counting".
    r"^\[poll\]\s",
    r"^(quick|community)?\s*poll\s*[:\-–]",
    # Contribution-farming tasks (2027-01-01 digest: "Add a one-line
    # docstring to any Python solution (5 min)" scored 80). The target
    # is deliberately unspecified ("any ...", "your name") so anyone
    # can farm a merged PR; there is no scoped change to claim and
    # dozens of identical PRs compete. Anchored tight so scoped work
    # still passes: "Add docstring to the Parser class", "Add retry
    # handling to any failed request".
    r"\b(?:add|write)\b[^.!?]{0,40}\b(?:docstring|comment)s?\b[^.!?]{0,30}\b(?:to|on) any\b",
    r"^(?:add|contribute)\s+your\s+(?:name|profile|details|card|quote)(?:\s+(?:card|page))?(?:\s+to\b|\s*$|\s*[:\-–])",
    r"^(?:add|contribute)\s+(?:your|a)\s+(?:name|profile)\s+to\s+(?:the\s+)?(?:contributors?|list)\b",
]
_TITLE_RX = [re.compile(p, re.I) for p in _NONCODE_TITLE_PATTERNS]

# Matched against title + body: asks that need a physical product, a place,
# or a person rather than a code change.
_NONCODE_TEXT_PATTERNS = [
    r"independent testing wanted",                       # hardware test call, e.g. telescope mount
    r"\bowners of\b[^.!?]{0,80}\b(wanted|needed|invited)\b",  # "Owners of an EQ3 Pro ... wanted"
]
_TEXT_RX = [re.compile(p, re.I) for p in _NONCODE_TEXT_PATTERNS]

def is_spam(title: str, repo: str = "") -> bool:
    text = f"{title} {repo}"
    return any(rx.search(text) for rx in _RX)

# Eval-scenario fixture issues (2026-12-17: silenceJT/acl-agent-audit#4
# topped the digest — "Scenario: card surcharge disguised as a service
# fee" asks for a must/must_not agent-eval fixture with category and
# status fields, not a code change). The title alone is not enough
# ("Scenario: login fails on Safari" is a bug report), so require the
# "Scenario:" prefix AND at least two fixture-authoring markers in the
# body before dropping the issue.
_SCENARIO_TITLE_RX = re.compile(r"^scenario\s*[:\-–]", re.I)
_SCENARIO_MARKERS = [
    r"must_not", r"scenario idea", r"next free id",
    r"status:\s*`?draft", r"category\s+`",
]

def _is_scenario_fixture(title: str, body: str = "") -> bool:
    if not _SCENARIO_TITLE_RX.search(title or ""):
        return False
    text = body or ""
    return sum(1 for m in _SCENARIO_MARKERS
               if re.search(m, text, re.I)) >= 2

# Poll / quick-vote issues (2026-12-30: nickfast2025/CommerceGEO#8
# topped the digest at 90 — "Quick vote ... React to this opening
# post ... Vote on this post by ... No code needed"). The title is
# often just a question, so require at least two voting markers in
# the body before dropping it. A single marker is not enough: "no
# code needed, just update the README" is a claimable docs task,
# and a feature request can legitimately describe users voting.
_POLL_MARKERS = [
    r"\bquick vote\b",
    r"\bvote on this (post|issue|thread)\b",
    r"\breact to this (opening )?post\b",
    r"\bcast your vote\b",
    r"\bno code needed\b",
]

def _is_poll_issue(body: str = "") -> bool:
    text = body or ""
    return sum(1 for m in _POLL_MARKERS
               if re.search(m, text, re.I)) >= 2

def is_noncode(title: str, body: str = "") -> bool:
    """True when the issue is not claimable code/docs work: a physical
    hardware test, a survey, an event, a hiring post, an eval /
    red-team probe filed against an agent repo, an eval-scenario
    fixture (must/must_not authoring), a welcome/announcement
    meta-issue pointing at other issues, a poll / quick vote, or a
    contribution-farming task with no scoped target ("add a docstring
    to any ...", "add your name ...")."""
    if any(rx.search(title) for rx in _TITLE_RX):
        return True
    if _is_scenario_fixture(title, body):
        return True
    if _is_poll_issue(body):
        return True
    return any(rx.search(f"{title}\n{body or ''}") for rx in _TEXT_RX)

# Labels a maintainer applies when an issue is not claimable right now,
# however welcoming its other labels look: an issue can carry both
# "good first issue" and "blocked" (the beginner label is rarely removed
# when the blocker lands), and scoring only ever rewarded the beginner
# label. Kept tight to unambiguous dead ends — "needs discussion" /
# "needs info" are deliberately absent, since those can still be
# claimable after a clarifying comment.
_BLOCKING_LABELS = {
    "blocked", "on hold", "wontfix", "won't fix", "duplicate",
    "invalid", "do not work",
}

def _normalise_label(label: str) -> str:
    text = str(label or "").lower().replace("\u2019", "'")
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # "status: blocked" / "state - on hold" style prefixes.
    return re.sub(r"^(status|state) ", "", text)

def blocking_labels(labels) -> list[str]:
    """Original labels that mark an issue as not claimable right now.

    Matches the normalised label exactly ("on-hold", "status: blocked",
    "Won't fix"), plus "blocked ..." forms like "blocked by upstream".
    Word-level matching keeps "unblocked" and ordinary labels such as
    "good first issue" / "help wanted" clear.
    """
    out = []
    for label in labels or []:
        norm = _normalise_label(label)
        if norm in _BLOCKING_LABELS or norm.startswith("blocked "):
            out.append(str(label))
    return out

def filter_issues(issues):
    # A closed issue is done (or wontfix'd) — never claimable, however
    # welcoming its labels still look. Same for a locked issue: it
    # accepts no new comments, so the claim-first flow
    # the digest prep pack prescribes is impossible on it — drop it
    # however well it would score. Same for a blocking label: the
    # maintainer has already said this one cannot be worked on now.
    return [i for i in issues
            if str(getattr(i, "state", "open") or "open").lower() != "closed"
            and not getattr(i, "locked", False)
            and not blocking_labels(getattr(i, "labels", []) or [])
            and not is_spam(i.title, i.repo)
            and not is_noncode(i.title, getattr(i, "body", "") or "")]
