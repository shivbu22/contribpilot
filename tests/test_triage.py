import json
from datetime import datetime, timezone

import pytest

from contribpilot.scoring import Issue
from contribpilot.triage import (
    IssueSummary, format_report, issue_from_export, load_export,
    parse_issue_ref, summarise, triage_issue,
)

NOW = datetime(2026, 12, 5, tzinfo=timezone.utc)

GOOD_EXPORT = {
    "title": "Add --json output to list command",
    "html_url": "https://github.com/example/data-cli/issues/88",
    "repository_url": "https://api.github.com/repos/example/data-cli",
    "labels": [{"name": "good first issue"}, {"name": "help wanted"}],
    "assignees": [],
    "comments": 1,
    "created_at": "2026-11-20T10:00:00Z",
    "updated_at": "2026-12-03T10:00:00Z",
    "body": "Users want machine-readable output. " * 12,
}

GH_EXPORT = {
    "title": "Fix typo in quickstart",
    "html_url": "https://github.com/example/awesome-tool/issues/12",
    "labels": ["good first issue", "documentation"],
    "assignees": [{"login": "someone"}],
    "comments": 2,
    "created_at": "2026-11-20T10:00:00Z",
    "updated_at": "2026-11-27T10:00:00Z",
    "body": "The quickstart example uses a removed flag. " * 8,
}


def test_issue_from_export_api_shape():
    i = issue_from_export(GOOD_EXPORT)
    assert i.title == "Add --json output to list command"
    assert i.repo == "example/data-cli"
    assert i.labels == ["good first issue", "help wanted"]
    assert i.assignees == 0
    assert i.comments == 1


def test_issue_from_export_gh_shape_string_labels_and_assignee_list():
    i = issue_from_export(GH_EXPORT)
    assert i.labels == ["good first issue", "documentation"]
    assert i.assignees == 1
    assert i.repo == "example/awesome-tool"


def test_issue_from_export_repo_from_html_url_when_no_repository_url():
    i = issue_from_export({**GOOD_EXPORT, "repository_url": None})
    assert i.repo == "example/data-cli"


def test_issue_from_export_assignees_as_int():
    i = issue_from_export({**GOOD_EXPORT, "assignees": 2})
    assert i.assignees == 2


def test_issue_from_export_rejects_empty_and_non_dict():
    with pytest.raises(ValueError):
        issue_from_export({})
    with pytest.raises(ValueError):
        issue_from_export(["not", "a", "dict"])


def test_parse_issue_ref_short_and_url():
    assert parse_issue_ref("octocat/hello-world#42") == ("octocat", "hello-world", 42)
    assert parse_issue_ref("https://github.com/octocat/hello-world/issues/42") == (
        "octocat", "hello-world", 42)


def test_parse_issue_ref_rejects_garbage():
    for bad in ("", "octocat/hello-world", "octocat/hello-world#x",
                "https://github.com/octocat/hello-world/pull/42",
                "https://example.com/a/b/issues/1"):
        with pytest.raises(ValueError):
            parse_issue_ref(bad)


def test_strong_issue_verdict_yes():
    s = summarise(issue_from_export(GOOD_EXPORT), now=NOW)
    assert s.score == 90  # 20+20+15+15+10+10
    assert s.verdict == "Yes"
    assert "worth claiming" in s.verdict_reason
    assert s.flags == []
    assert s.age_days == pytest.approx(14.58, abs=0.05)
    assert s.updated_days == pytest.approx(1.58, abs=0.05)


def test_assigned_issue_verdict_no_even_with_high_score():
    data = {**GH_EXPORT, "updated_at": "2026-12-03T10:00:00Z"}
    s = summarise(issue_from_export(data), now=NOW)
    assert s.score == 70  # 20+15+15+10+10, no unassigned points
    assert s.verdict == "No"
    assert "already assigned" in s.verdict_reason
    assert any("assigned" in f for f in s.flags)


def test_mid_score_verdict_maybe_names_weakest_factor():
    data = {**GOOD_EXPORT, "labels": [], "updated_at": "2026-10-01T10:00:00Z"}
    s = summarise(issue_from_export(data), now=NOW)
    assert s.score == 55  # 20 unassigned + 15 low comments + 10 fresh + 10 detailed
    assert s.verdict == "Maybe"
    assert "no beginner label" in s.verdict_reason


def test_weak_issue_verdict_probably_not():
    data = {**GOOD_EXPORT, "labels": [], "comments": 12,
            "created_at": "2025-01-01T10:00:00Z",
            "updated_at": "2025-06-01T10:00:00Z", "body": "short"}
    s = summarise(issue_from_export(data), now=NOW)
    assert s.score == 20  # unassigned only
    assert s.verdict == "Probably not"
    assert "high competition" in s.verdict_reason
    assert any("12 comments" in f for f in s.flags)
    assert any("thin description" in f for f in s.flags)


def test_stale_issue_capped_at_maybe():
    data = {**GOOD_EXPORT, "created_at": "2026-01-01T10:00:00Z",
            "updated_at": "2026-05-01T10:00:00Z"}
    s = summarise(issue_from_export(data), now=NOW)
    assert s.score == 65  # 20+20+15+10, no activity/freshness points
    assert s.verdict == "Maybe"
    assert "stale" in s.verdict_reason
    assert any("stale" in f for f in s.flags)


def test_many_comments_flagged_but_still_yes_when_score_high():
    data = {**GOOD_EXPORT, "comments": 9}
    s = summarise(issue_from_export(data), now=NOW)
    assert s.score == 75  # 20+20+0+15+10+10
    assert s.verdict == "Yes"
    assert any("9 comments" in f for f in s.flags)


def test_thin_body_flagged():
    data = {**GOOD_EXPORT, "body": "do it"}
    s = summarise(issue_from_export(data), now=NOW)
    assert any("thin description" in f for f in s.flags)


def test_as_dict_round_trip():
    s = summarise(issue_from_export(GOOD_EXPORT), now=NOW)
    d = s.as_dict()
    assert json.loads(json.dumps(d)) == d
    assert d["verdict"] == "Yes"
    assert d["score"] == 90
    assert d["labels"] == ["good first issue", "help wanted"]


def test_format_report_shows_facts_and_verdict():
    s = summarise(issue_from_export(GOOD_EXPORT), now=NOW)
    out = format_report(s)
    assert "Add --json output" in out
    assert "labels:    good first issue, help wanted" in out
    assert "comments:  1" in out
    assert "score:     90/100" in out
    assert "Verdict: Yes — worth claiming" in out


def test_format_report_shows_none_labels_and_flags():
    data = {**GOOD_EXPORT, "labels": [], "comments": 12, "body": "x"}
    s = summarise(issue_from_export(data), now=NOW)
    out = format_report(s)
    assert "labels:    none" in out
    assert "flag:" in out
    assert "Verdict: Maybe" in out  # 45/100: unassigned + active + fresh, no label/detail


def test_triage_issue_with_fixture_is_offline():
    s = triage_issue("example/data-cli#88", data=GOOD_EXPORT, now=NOW)
    assert isinstance(s, IssueSummary)
    assert s.verdict == "Yes"
    assert s.issue.url == GOOD_EXPORT["html_url"]


def test_load_export_round_trip(tmp_path):
    path = tmp_path / "issue.json"
    path.write_text(json.dumps(GOOD_EXPORT))
    assert load_export(str(path))["title"] == GOOD_EXPORT["title"]
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([1, 2]))
    with pytest.raises(ValueError):
        load_export(str(bad))


def test_cli_triage_with_file(tmp_path, capsys):
    from contribpilot.cli import main
    fixture = tmp_path / "issue.json"
    fixture.write_text(json.dumps(GOOD_EXPORT))
    assert main(["triage", "example/data-cli#88", "--file", str(fixture)]) == 0
    out = capsys.readouterr().out
    assert "Verdict: Yes" in out
    assert "90/100" in out


def test_cli_triage_json_flag(tmp_path, capsys):
    from contribpilot.cli import main
    fixture = tmp_path / "issue.json"
    fixture.write_text(json.dumps(GOOD_EXPORT))
    assert main(["triage", "example/data-cli#88", "--file", str(fixture), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "Yes"
    assert data["score"] == 90


def test_cli_triage_bad_ref_exits_1(capsys):
    from contribpilot.cli import main
    assert main(["triage", "not-a-ref"]) == 1
    assert "triage:" in capsys.readouterr().err


def test_cli_triage_missing_file_exits_1(capsys):
    from contribpilot.cli import main
    assert main(["triage", "a/b#1", "--file", "/nonexistent/issue.json"]) == 1
    assert "triage:" in capsys.readouterr().err
