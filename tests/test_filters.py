from contribpilot.filters import is_spam, filter_issues
from contribpilot.scoring import Issue

def test_bounty_filtered():
    assert is_spam("[BOUNTY: 3 RTC] Add RustChain to any awesome-list")
    assert is_spam("[bounty: 74000 ETH] start building company town")

def test_normal_kept():
    assert not is_spam("Fix typo in quickstart example", "example/awesome-tool")

def test_filter_issues():
    a = Issue(title="Fix bug", url="u1", repo="a/b")
    b = Issue(title="[BOUNTY: 1 RTC] Upvote 10 Videos", url="u2", repo="c/d")
    assert filter_issues([a, b]) == [a]
