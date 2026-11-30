import json
import pytest
from datetime import datetime, timezone
from contribpilot.repo_vet import (
    vet_repo, format_report, parse_repo, load_fixture, verdict_for, VetResult,
)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)

FRIENDLY = {
    "community": {"files": {
        "contributing": "https://api.github.com/repos/a/b/contents/CONTRIBUTING.md",
        "code_of_conduct": "https://api.github.com/repos/a/b/contents/CODE_OF_CONDUCT.md",
        "issue_template": "https://api.github.com/repos/a/b/contents/.github/ISSUE_TEMPLATE",
        "pull_request_template": "https://api.github.com/repos/a/b/contents/.github/PULL_REQUEST_TEMPLATE.md",
        "license": "https://api.github.com/repos/a/b/contents/LICENSE",
        "readme": "https://api.github.com/repos/a/b/contents/README.md",
        "description": "https://api.github.com/repos/a/b",
    }},
    "repo": {"pushed_at": "2026-11-29T10:00:00Z", "open_issues_count": 12,
             "has_issues": True, "archived": False},
}

BARE = {
    "community": {"files": {}},
    "repo": {"pushed_at": "2025-01-01T00:00:00Z", "open_issues_count": 0,
             "has_issues": True, "archived": False},
}


def test_friendly_repo_scores_100():
    r = vet_repo("a/b", data=FRIENDLY, now=NOW)
    assert r.score == 100
    assert r.verdict.startswith("Welcoming")


def test_bare_repo_scores_zero():
    r = vet_repo("a/b", data=BARE, now=NOW)
    assert r.score == 0
    assert r.verdict.startswith("Cold")


def test_partial_repo_scores_between():
    data = {"community": {"files": {"contributing": "x", "readme": "x"}},
            "repo": {"pushed_at": "2026-10-31T00:00:00Z",  # 30.4d ago -> 31-90d band
                     "open_issues_count": 3, "has_issues": True, "archived": False}}
    r = vet_repo("a/b", data=data, now=NOW)
    # contributing 20 + readme 5 + activity 10 (31-90d) + issues 10 = 45
    assert r.score == 45
    assert r.verdict.startswith("Cold")


def test_activity_31_to_90_days_worth_10():
    data = {"community": {"files": {}},
            "repo": {"pushed_at": "2026-10-15T00:00:00Z",  # 46d ago
                     "open_issues_count": 1, "has_issues": True, "archived": False}}
    r = vet_repo("a/b", data=data, now=NOW)
    assert r.score == 20  # activity 10 + issues 10
    assert any(c.label == "Recent activity" and c.points == 10 for c in r.checks)


def test_archived_repo_gets_no_issue_points():
    data = {"community": {"files": {"contributing": "x"}},
            "repo": {"pushed_at": "2026-11-29T00:00:00Z", "open_issues_count": 50,
                     "has_issues": True, "archived": True}}
    r = vet_repo("a/b", data=data, now=NOW)
    assert r.score == 40  # contributing 20 + activity 20, archived kills issue points
    assert any(c.label == "Issues open" and not c.passed for c in r.checks)


def test_issues_disabled_gets_no_issue_points():
    data = {"community": {"files": {}},
            "repo": {"pushed_at": "2026-11-29T00:00:00Z", "open_issues_count": 0,
                     "has_issues": False, "archived": False}}
    r = vet_repo("a/b", data=data, now=NOW)
    assert r.score == 20  # activity only


def test_verdict_boundaries():
    assert verdict_for(75).startswith("Welcoming")
    assert verdict_for(74).startswith("Mixed")
    assert verdict_for(50).startswith("Mixed")
    assert verdict_for(49).startswith("Cold")


def test_parse_repo_rejects_bad_slug():
    with pytest.raises(ValueError):
        parse_repo("just-a-name")
    with pytest.raises(ValueError):
        parse_repo("a/b/c")
    assert parse_repo("  octocat/hello-world  ") == ("octocat", "hello-world")


def test_format_report_lists_checks_and_verdict():
    r = vet_repo("a/b", data=FRIENDLY, now=NOW)
    out = format_report(r)
    assert "a/b — 100/100" in out
    assert "Welcoming" in out
    assert "CONTRIBUTING.md" in out
    assert "✓" in out


def test_format_report_marks_missing_checks():
    r = vet_repo("a/b", data=BARE, now=NOW)
    out = format_report(r)
    assert "✗" in out and "no CONTRIBUTING.md" in out


def test_as_dict_round_trips():
    r = vet_repo("a/b", data=FRIENDLY, now=NOW)
    d = r.as_dict()
    assert d["repo"] == "a/b" and d["score"] == 100
    assert len(d["checks"]) == 9  # 7 file checks + activity + issues


def test_load_fixture_from_file(tmp_path):
    p = tmp_path / "fixture.json"
    p.write_text(json.dumps(FRIENDLY))
    data = load_fixture(str(p))
    assert vet_repo("a/b", data=data, now=NOW).score == 100


def test_load_fixture_rejects_bad_shape(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"nope": True}))
    with pytest.raises(ValueError):
        load_fixture(str(p))
