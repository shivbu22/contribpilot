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

def is_noncode(title: str, body: str = "") -> bool:
    """True when the issue is not claimable code/docs work: a physical
    hardware test, a survey, an event, a hiring post, or an eval /
    red-team probe filed against an agent repo."""
    if any(rx.search(title) for rx in _TITLE_RX):
        return True
    return any(rx.search(f"{title}\n{body or ''}") for rx in _TEXT_RX)

def filter_issues(issues):
    return [i for i in issues
            if not is_spam(i.title, i.repo)
            and not is_noncode(i.title, getattr(i, "body", "") or "")]
