"""Spam/bounty filter. Live results surface token-bounty farming repos;
those PRs waste time and can harm an account's reputation. Filter them out."""
from __future__ import annotations
import re
SPAM_PATTERNS = [
    r"\bbounty\b", r"\bairdrop\b", r"\b\d+\s*(rtc|eth|usdt|sol)\b", r"\btoken\b.*\breward",
    r"starstruck", r"leave.*comment.*video", r"upvote \d+",
]
_RX = [re.compile(p, re.I) for p in SPAM_PATTERNS]

def is_spam(title: str, repo: str = "") -> bool:
    text = f"{title} {repo}"
    return any(rx.search(text) for rx in _RX)

def filter_issues(issues):
    return [i for i in issues if not is_spam(i.title, i.repo)]
