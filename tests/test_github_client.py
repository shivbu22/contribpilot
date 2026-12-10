"""Tests for github_client.search_with_fallbacks (offline, mocked HTTP)."""
import io
import json
from unittest.mock import patch

from contribpilot.github_client import POOLS, search_with_fallbacks


def _payload(items):
    return json.dumps({"items": items}).encode()


def _item(url, title="Fix typo in docs", labels=("good first issue",)):
    return {
        "title": title,
        "html_url": url,
        "repository_url": "https://api.github.com/repos/o/r",
        "labels": [{"name": l} for l in labels],
        "assignees": [],
        "comments": 1,
        "created_at": "2026-11-20T10:00:00Z",
        "updated_at": "2026-12-07T10:00:00Z",
        "body": "A detailed description of the fix. " * 5,
    }


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _run(payloads, seen=frozenset()):
    """Run search_with_fallbacks with urlopen returning payloads in order."""
    calls = []
    it = iter(payloads)

    def fake_urlopen(req, timeout=30):
        calls.append(req.full_url)
        return _Resp(next(it))

    with patch("contribpilot.github_client.urllib.request.urlopen", fake_urlopen):
        result = search_with_fallbacks("python", seen)
    return result, calls


def test_primary_pool_used_when_fresh():
    (issues, note), calls = _run([_payload([_item("https://github.com/o/r/issues/1")])])
    assert len(calls) == 1  # no fallback query issued
    assert [i.url for i in issues] == ["https://github.com/o/r/issues/1"]
    assert note == POOLS[0][2]


def test_falls_through_to_widened_pool_when_primary_all_seen():
    seen = {"https://github.com/o/r/issues/1"}
    (issues, note), calls = _run([
        _payload([_item("https://github.com/o/r/issues/1")]),
        _payload([_item("https://github.com/o/r/issues/2")]),
    ], seen=seen)
    assert len(calls) == 2
    assert [i.url for i in issues] == ["https://github.com/o/r/issues/2"]
    assert note == POOLS[1][2]


def test_falls_through_to_help_wanted_label():
    seen = {"https://github.com/o/r/issues/1", "https://github.com/o/r/issues/2"}
    (issues, note), calls = _run([
        _payload([_item("https://github.com/o/r/issues/1")]),
        _payload([_item("https://github.com/o/r/issues/2")]),
        _payload([_item("https://github.com/o/r/issues/3", labels=("help wanted",))]),
    ], seen=seen)
    assert len(calls) == 3
    assert "help+wanted" in calls[2] or "help%20wanted" in calls[2]
    assert [i.url for i in issues] == ["https://github.com/o/r/issues/3"]
    assert note == POOLS[2][2]


def test_all_pools_dry_returns_empty_with_note():
    seen = {"https://github.com/o/r/issues/1"}
    (issues, note), calls = _run([
        _payload([_item("https://github.com/o/r/issues/1")]),
        _payload([_item("https://github.com/o/r/issues/1")]),
        _payload([_item("https://github.com/o/r/issues/1")]),
    ], seen=seen)
    assert issues == []
    assert len(calls) == 3
    assert "exhausted" in note


def test_spam_filtered_before_freshness_check():
    # A pool whose only issue is a bounty ad counts as dry, so we fall through.
    (issues, note), calls = _run([
        _payload([_item("https://github.com/o/r/issues/9",
                         title="[BOUNTY: 3 RTC] Add RustChain to any awesome-list")]),
        _payload([_item("https://github.com/o/r/issues/2")]),
    ])
    assert len(calls) == 2
    assert [i.url for i in issues] == ["https://github.com/o/r/issues/2"]
    assert note == POOLS[1][2]


def test_pool_queries_hit_expected_params():
    (_, _), calls = _run([_payload([_item("https://github.com/o/r/issues/1")])])
    assert "stars%3A%3E%3D50" in calls[0] or "stars%3A>=50" in calls[0]
    assert "good+first+issue" in calls[0] or "good%20first%20issue" in calls[0]
